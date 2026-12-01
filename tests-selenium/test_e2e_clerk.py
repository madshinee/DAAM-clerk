"""Tests E2E : application Next.js + Clerk + API Spring Boot (portage de DAAM/tests-selenium).

Prérequis : API sur http://localhost:8091 (CLERK_ISSUER défini), front sur http://localhost:3000,
Chrome, et les keys Clerk dans ../web/.env.local (instance de DÉVELOPPEMENT uniquement).

Comptes de test : le script crée (ou réutilise) deux utilisateurs de test via la Backend API Clerk :
    nacho+clerk_test@example.com   rôle "user"
    rouhou+clerk_test@example.com  sans rôle
Les adresses "+clerk_test" n'envoient aucun email : en développement, le code est toujours 424242.

Lancement :
    python test_e2e_clerk.py                 # tous les scénarios (A, C, D)
    python test_e2e_clerk.py --only A        # parcours fonctionnel (navigateur)
    python test_e2e_clerk.py --only C        # sécurité côté application (navigateur + API)
    python test_e2e_clerk.py --only D        # validation des jetons par l'API (requests, sans navigateur)
    python test_e2e_clerk.py --headless      # scénarios A/C sans fenêtre Chrome
    python test_e2e_clerk.py --slow          # ajoute D5 (expiration du jeton, environ 2 min d'attente)
    python test_e2e_clerk.py --pause 5       # mode démo : pauses de 5 s au lieu de 3
    python test_e2e_clerk.py --fast          # sans pauses (exécution rapide, ex. en CI)

Par défaut, avec la fenêtre visible, le script tourne en MODE DÉMO : un bandeau décrit chaque
étape, la saisie est lente et chaque écran reste affiché quelques secondes.

Correspondance avec la version Keycloak :
    A1  parcours complet          -> identique, avec la page de connexion Clerk au lieu de Keycloak
    C1  mauvais mot de passe      -> mauvais code de vérification (connexion sans mot de passe)
    C2  session après logout      -> identique, la session est vérifiée via la Backend API Clerk
    C3  API sans token            -> identique
    D1-D4 protocole OAuth2/PKCE   -> remplacés : Clerk n'utilise pas ce flux pour sa connexion.
                                    On teste à la place ce que l'API vérifie : rôle, signature,
                                    algorithme, révocation, expiration.

Captures dans ./captures. Chaque étape est indépendante : un échec n'empêche pas les suivantes.
"""
import base64
import json
import os
import pathlib
import sys
import time
import urllib.parse as urlparse

import requests
from selenium import webdriver
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait

HERE = pathlib.Path(__file__).parent
APP = "http://localhost:3000/"
SERVICE = "http://localhost:8091"
CLERK_API = "https://api.clerk.com/v1"
TEST_CODE = "424242"
USER_EMAIL = "nacho+clerk_test@example.com"
NOROLE_EMAIL = "rouhou+clerk_test@example.com"


def _read_env(path):
    env = {}
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                env[k.strip()] = v.strip()
    return env


_ENV = _read_env(HERE.parent / "web" / ".env.local")
SECRET_KEY = os.environ.get("CLERK_SECRET_KEY") or _ENV.get("CLERK_SECRET_KEY", "")
PUBLISHABLE_KEY = _ENV.get("NEXT_PUBLIC_CLERK_PUBLISHABLE_KEY", "")


def _issuer_from_publishable_key(pk):
    # La publishable key contient le domaine du Frontend API encodé en base64 (suivi de "$").
    raw = pk.split("_", 2)[-1]
    host = base64.b64decode(raw + "=" * (-len(raw) % 4)).decode().rstrip("$")
    return f"https://{host}"


if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")  # accents lisibles dans la console Windows

ISSUER = os.environ.get("CLERK_ISSUER") or _issuer_from_publishable_key(PUBLISHABLE_KEY)

OUT = HERE / "captures"
OUT.mkdir(exist_ok=True)
results = []

# Mode démo (par défaut avec fenêtre visible) : pauses et saisie lente pour qu'un humain suive.
# --fast ou --headless : vitesse normale. --pause N : durée des pauses en secondes (3 par défaut).
DEMO = "--headless" not in sys.argv and "--fast" not in sys.argv
PAUSE = float(sys.argv[sys.argv.index("--pause") + 1]) if "--pause" in sys.argv else 3.0
TYPE_DELAY = 0.12


# ===================== utilitaires =====================
def new_driver():
    o = webdriver.ChromeOptions()
    o.add_argument("--window-size=1400,900")
    if "--headless" in sys.argv:
        o.add_argument("--headless=new")
    return webdriver.Chrome(options=o)


def wait(d, cond, t=30):
    return WebDriverWait(d, t).until(cond)


def demo_pause(d, label):
    """En mode démo : affiche un bandeau décrivant l'étape, puis laisse le temps de regarder."""
    if not DEMO:
        return
    try:
        d.execute_script(
            "let b=document.getElementById('__e2e_banner');"
            "if(!b){b=document.createElement('div');b.id='__e2e_banner';document.body.appendChild(b);}"
            "b.style.cssText='position:fixed;left:16px;right:16px;bottom:16px;z-index:2147483647;"
            "padding:12px 16px;border-radius:8px;background:#4f46e5;color:#fff;"
            "font:600 16px system-ui,sans-serif;box-shadow:0 4px 16px rgba(0,0,0,.3)';"
            "b.textContent=arguments[0];", label)
    except Exception:
        pass
    time.sleep(PAUSE)
    try:
        d.execute_script("const b=document.getElementById('__e2e_banner'); if(b) b.remove();")
    except Exception:
        pass


def type_text(element, text):
    """Saisie caractère par caractère en mode démo."""
    if not DEMO:
        element.send_keys(text)
        return
    for ch in text:
        element.send_keys(ch)
        time.sleep(TYPE_DELAY)


def shot(d, name, label=None):
    time.sleep(0.6)
    try:
        d.save_screenshot(str(OUT / f"{name}.png"))
    except Exception as exc:
        print(f"(capture ratée pour {name} : {exc})")
    demo_pause(d, label or name)


def check(label, is_ok):
    results.append((label, bool(is_ok)))
    print(("PASS" if is_ok else "FAIL"), "-", label, flush=True)
    if DEMO:
        time.sleep(0.5)


def run(name, func, *args):
    """Exécute une étape : une exception est enregistrée comme échec, sans arrêter les suivantes."""
    try:
        func(*args)
    except Exception as exc:
        short = str(exc).strip().splitlines()[0] if str(exc).strip() else ""
        check(f"{name} : exception inattendue ({exc.__class__.__name__} {short})", False)


def decode_payload(jwt):
    part = jwt.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def b64url(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


# ===================== Backend API Clerk (comptes et sessions de test) =====================
def clerk(method, path, **kw):
    if method in ("POST", "PATCH") and "json" not in kw:
        kw["json"] = {}  # la Backend API exige un corps JSON, même vide
    r = requests.request(method, f"{CLERK_API}{path}",
                         headers={"Authorization": f"Bearer {SECRET_KEY}"}, timeout=15, **kw)
    if r.status_code >= 400:
        raise RuntimeError(f"Backend API {method} {path} : HTTP {r.status_code} {r.text[:200]}")
    return r.json() if r.text else {}


def ensure_user(email, roles):
    """Retourne l'id d'un utilisateur de test, créé si besoin, avec exactement ces rôles."""
    found = clerk("GET", "/users", params={"email_address": email})
    if found:
        user_id = found[0]["id"]
    else:
        user_id = clerk("POST", "/users", json={
            "email_address": [email],
            "skip_password_requirement": True,
        })["id"]
    clerk("PATCH", f"/users/{user_id}/metadata",
          json={"public_metadata": {"roles": roles} if roles else {"roles": None}})
    return user_id


def new_session_token(user_id):
    """Crée une session de test pour l'utilisateur et retourne (session_id, jwt)."""
    session_id = clerk("POST", "/sessions", json={"user_id": user_id})["id"]
    jwt = clerk("POST", f"/sessions/{session_id}/tokens")["jwt"]
    return session_id, jwt


def api_planets(token=None):
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    return requests.get(f"{SERVICE}/planets", headers=headers, timeout=10)


# ===================== utilitaires navigateur (pages Clerk) =====================
def on_app(d):
    return d.current_url.startswith(APP)


def on_clerk_sign_in(d):
    host = urlparse.urlparse(d.current_url).hostname or ""
    return host.endswith(".accounts.dev") and "/sign-in" in d.current_url


def signed_out_header(d):
    return bool(d.find_elements(By.XPATH, "//header//button[normalize-space()='Sign in']"))


def signed_in_header(d):
    return bool(d.find_elements(By.CSS_SELECTOR, "header .cl-userButtonTrigger"))


def clerk_enter_email(d, email):
    field = wait(d, EC.element_to_be_clickable((By.CSS_SELECTOR, "input[name='identifier']")))
    field.clear()
    type_text(field, email)
    demo_pause(d, f"Saisie de l'email de test : {email}")
    d.find_element(By.CSS_SELECTOR, ".cl-formButtonPrimary").click()


def clerk_enter_code(d, code):
    """Saisit le code à usage unique (Clerk affiche un champ OTP ou plusieurs cases)."""
    selector = "input[autocomplete='one-time-code'], input[name='code'], input[name^='codeInput']"
    first = wait(d, EC.element_to_be_clickable((By.CSS_SELECTOR, selector)))
    demo_pause(d, f"Clerk demande le code de vérification (code de test : {code})")
    first.click()
    for ch in code:
        ActionChains(d).send_keys(ch).perform()
        if DEMO:
            time.sleep(TYPE_DELAY * 3)


def clerk_sign_in(d, email, code=TEST_CODE):
    clerk_enter_email(d, email)
    clerk_enter_code(d, code)


def sign_out(d):
    wait(d, EC.element_to_be_clickable((By.CSS_SELECTOR, "header .cl-userButtonTrigger"))).click()
    button = wait(d, EC.element_to_be_clickable(
        (By.XPATH, "//button[contains(normalize-space(),'Sign out')]")))
    demo_pause(d, "Menu utilisateur Clerk ouvert : clic sur « Sign out »")
    button.click()
    wait(d, lambda x: on_app(x) and signed_out_header(x))


# ===================== A : parcours fonctionnel (navigateur) =====================
def _a1_ouverture(d):
    d.get(APP)
    wait(d, lambda x: signed_out_header(x))
    shot(d, "A1-01-app-non-connectee", "A1 · Application ouverte, utilisateur non connecté")
    check("A1 App ouverte : bouton « Sign in » visible, pas d'avatar utilisateur", not signed_in_header(d))
    body = d.find_element(By.TAG_NAME, "body").text
    check("A1 Endpoint public /public appelé sans token", '"message":"public"' in body)


def _a1_redirection(d):
    d.get(APP + "planets")
    wait(d, lambda x: on_clerk_sign_in(x))
    wait(d, EC.presence_of_element_located((By.CSS_SELECTOR, "input[name='identifier']")))
    shot(d, "A1-02-redirection-clerk", "A1 · Page protégée : redirection vers la connexion Clerk")
    check("A1 Page protégée : redirection vers la page de connexion Clerk", on_clerk_sign_in(d))
    redirect = urlparse.parse_qs(urlparse.urlparse(d.current_url).query).get("redirect_url", [""])[0]
    check("A1 redirect_url ramène vers /planets après connexion", redirect.startswith(APP + "planets"))


def _a1_connexion(d):
    clerk_sign_in(d, USER_EMAIL)
    wait(d, lambda x: on_app(x) and "/planets" in x.current_url)
    wait(d, EC.presence_of_element_located((By.XPATH, "//li[normalize-space()='Tatooine']")))
    shot(d, "A1-03-connecte-planetes", "A1 · Connecté : l'API renvoie la liste des planètes")
    check("A1 Retour sur l'app, connecté (avatar visible)", signed_in_header(d))
    check("A1 La liste des planètes est affichée (appel serveur avec le jeton)",
          bool(d.find_elements(By.XPATH, "//li[normalize-space()='Tatooine']")))
    wait(d, lambda x: "__clerk" not in x.current_url, t=10)
    check("A1 URL propre après connexion (pas de jeton dans la barre d'adresse)",
          "__clerk" not in d.current_url and "token" not in d.current_url.lower())


def _a1_stockage(d):
    local_keys = d.execute_script("return Object.keys(window.localStorage || {});")
    session_keys = d.execute_script("return Object.keys(window.sessionStorage || {});")
    check("A1 Aucun jeton dans localStorage",
          not any(("token" in k.lower() or "jwt" in k.lower()) for k in local_keys))
    check("A1 Aucun jeton dans sessionStorage",
          not any(("token" in k.lower() or "jwt" in k.lower()) for k in session_keys))
    cookie = d.get_cookie("__session")
    check("A1 Le jeton de session est dans le cookie __session", bool(cookie))
    if cookie:
        claims = decode_payload(cookie["value"])
        check("A1 Jeton de session à courte durée de vie (60 s au plus)", claims["exp"] - claims["iat"] <= 60)


def _a1_jeton(d):
    d.find_element(By.XPATH, "//button[normalize-space()='Call API from browser']").click()
    wait(d, EC.presence_of_element_located((By.XPATH, "//summary[contains(.,'Session token claims')]"))).click()
    pre = wait(d, EC.visibility_of_element_located((By.XPATH, "//details/pre")))
    d.execute_script("arguments[0].scrollIntoView({block: 'center'});", pre)
    shot(d, "A1-04-session-token", "A1 · Contenu du jeton Clerk (iss, azp, roles)")
    claims = json.loads(pre.text)
    check("A1 Appel API depuis le navigateur réussi (CORS autorisé)", "Tatooine" in d.page_source)
    check("A1 Jeton : iss = instance Clerk", claims.get("iss") == ISSUER)
    check("A1 Jeton : azp = http://localhost:3000", claims.get("azp") == APP.rstrip("/"))
    check("A1 Jeton : claim personnalisé roles = ['user']", claims.get("roles") == ["user"])


def _a1_deconnexion(d):
    sign_out(d)
    shot(d, "A1-05-deconnecte", "A1 · Déconnecté : retour à l'état initial")
    check("A1 Après déconnexion : retour à l'état non connecté", signed_out_header(d))


def a1_parcours_complet():
    d = new_driver()
    try:
        run("A1 ouverture", _a1_ouverture, d)
        run("A1 redirection", _a1_redirection, d)
        run("A1 connexion", _a1_connexion, d)
        run("A1 stockage", _a1_stockage, d)
        run("A1 jeton", _a1_jeton, d)
        run("A1 déconnexion", _a1_deconnexion, d)
    finally:
        d.quit()


# ===================== C : sécurité côté application =====================
def c1_mauvais_code():
    d = new_driver()
    try:
        d.get(APP + "planets")
        wait(d, lambda x: on_clerk_sign_in(x))
        clerk_sign_in(d, USER_EMAIL, code="000000")
        wait(d, lambda x: "incorrect" in x.page_source.lower() or "invalid" in x.page_source.lower())
        shot(d, "C1-mauvais-code", "C1 · Mauvais code : Clerk refuse la connexion")
        check("C1 Mauvais code de vérification : on reste sur Clerk et une erreur s'affiche",
              on_clerk_sign_in(d) or not on_app(d))
    finally:
        d.quit()


def _c2_rechargement(d, ctx):
    d.get(APP + "planets")
    wait(d, lambda x: on_clerk_sign_in(x))
    clerk_sign_in(d, USER_EMAIL)
    wait(d, lambda x: on_app(x) and signed_in_header(x))
    ctx["session_id"] = d.execute_script("return window.Clerk && window.Clerk.session && window.Clerk.session.id;")
    sign_out(d)
    d.get(APP + "planets")
    wait(d, lambda x: on_clerk_sign_in(x))
    shot(d, "C2-rechargement-apres-logout", "C2 · Après déconnexion, la page protégée redemande la connexion")
    check("C2 Après déconnexion, /planets redemande la connexion", on_clerk_sign_in(d))


def _c2_session_clerk(ctx):
    session_id = ctx.get("session_id")
    check("C2 Identifiant de session récupéré avant la déconnexion", bool(session_id))
    if session_id:
        status = clerk("GET", f"/sessions/{session_id}")["status"]
        check(f"C2 La session Clerk est fermée côté serveur (statut : {status})", status != "active")


def c2_session_apres_deconnexion():
    d = new_driver()
    ctx = {}
    try:
        run("C2 rechargement", _c2_rechargement, d, ctx)
        run("C2 session Clerk", _c2_session_clerk, ctx)
    finally:
        d.quit()


def c3_acces_api_sans_login():
    r = api_planets()
    check("C3 API /planets sans token : HTTP 401", r.status_code == 401)

    r2 = api_planets("token-invalide")
    check("C3 bis API /planets avec un token invalide : HTTP 401", r2.status_code == 401)

    d = new_driver()
    try:
        d.get(f"{SERVICE}/planets")
        shot(d, "C3-api-sans-token", "C3 · Appel direct de l'API sans jeton : 401")
    finally:
        d.quit()


# ===================== D : validation des jetons par l'API (requests, sans navigateur) =====================
def d1_role_requis(ctx):
    _, jwt = new_session_token(ctx["user_id"])
    check("D1 Jeton valide avec le rôle « user » : HTTP 200", api_planets(jwt).status_code == 200)

    _, jwt_norole = new_session_token(ctx["norole_id"])
    check("D1 Jeton valide sans rôle : HTTP 403 (authentifié mais pas autorisé)",
          api_planets(jwt_norole).status_code == 403)
    ctx["jwt_norole"] = jwt_norole


def d2_jeton_falsifie(ctx):
    # On s'ajoute le rôle « user » dans le payload sans pouvoir re-signer : la signature ne correspond plus.
    header, payload, signature = ctx["jwt_norole"].split(".")
    claims = decode_payload(ctx["jwt_norole"])
    claims["roles"] = ["user", "admin"]
    forged = f"{header}.{b64url(json.dumps(claims).encode())}.{signature}"
    check("D2 Payload modifié (rôles ajoutés), signature d'origine : HTTP 401", api_planets(forged).status_code == 401)


def d3_algorithme_none(ctx):
    claims = decode_payload(ctx["jwt_norole"])
    claims["roles"] = ["user"]
    unsigned = f"{b64url(json.dumps({'alg': 'none', 'typ': 'JWT'}).encode())}.{b64url(json.dumps(claims).encode())}."
    check("D3 Jeton non signé (alg=none) : HTTP 401", api_planets(unsigned).status_code == 401)


def d4_revocation(ctx):
    session_id, jwt = new_session_token(ctx["user_id"])
    clerk("POST", f"/sessions/{session_id}/revoke")
    check("D4 Session révoquée côté Clerk",
          clerk("GET", f"/sessions/{session_id}")["status"] == "revoked")

    # Différence majeure avec Keycloak (D3 de la version Keycloak) : l'API valide le JWT seule,
    # sans appeler Clerk. Un jeton déjà émis reste donc accepté jusqu'à son expiration (60 s max).
    check("D4 Jeton déjà émis encore accepté après révocation (JWT sans état, 60 s max) : HTTP 200",
          api_planets(jwt).status_code == 200)

    try:
        clerk("POST", f"/sessions/{session_id}/tokens")
        refused = False
    except RuntimeError:
        refused = True
    check("D4 Impossible d'obtenir un nouveau jeton pour la session révoquée", refused)


def d5_expiration(ctx):
    _, jwt = new_session_token(ctx["user_id"])
    claims = decode_payload(jwt)
    # Spring Security tolère 60 s de décalage d'horloge après "exp".
    delay = max(0, claims["exp"] - time.time()) + 65
    print(f"   (D5 : attente de {int(delay)} s pour l'expiration du jeton...)", flush=True)
    time.sleep(delay)
    check("D5 Jeton expiré : HTTP 401", api_planets(jwt).status_code == 401)


def prepare_users(ctx):
    if not SECRET_KEY.startswith("sk_test_"):
        raise RuntimeError("CLERK_SECRET_KEY de développement (sk_test_) introuvable dans web/.env.local")
    ctx["user_id"] = ensure_user(USER_EMAIL, ["user"])
    ctx["norole_id"] = ensure_user(NOROLE_EMAIL, None)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--only") + 1] if "--only" in sys.argv else None
    ctx = {}
    run("Préparation des comptes de test", prepare_users, ctx)
    if only in (None, "A"):
        run("A1", a1_parcours_complet)
    if only in (None, "C"):
        run("C1", c1_mauvais_code)
        run("C2", c2_session_apres_deconnexion)
        run("C3", c3_acces_api_sans_login)
    if only in (None, "D") and "user_id" in ctx:
        run("D1", d1_role_requis, ctx)
        if "jwt_norole" in ctx:
            run("D2", d2_jeton_falsifie, ctx)
            run("D3", d3_algorithme_none, ctx)
        run("D4", d4_revocation, ctx)
        if "--slow" in sys.argv:
            run("D5", d5_expiration, ctx)
    ok = sum(r for _, r in results)
    print(f"\n{ok}/{len(results)} tests réussis")
    sys.exit(0 if ok == len(results) else 1)
