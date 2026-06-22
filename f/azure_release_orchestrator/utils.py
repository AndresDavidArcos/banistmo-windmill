import base64
import requests
import wmill

def obtener_auth_headers():
    pat_token = wmill.get_variable("f/azure_release_orchestrator/banistmo_devops").strip()
    user_pass = f":{pat_token}"
    b64_encoded = base64.b64encode(user_pass.encode("utf-8")).decode("utf-8")
    return {
        "Authorization": f"Basic {b64_encoded}",  
        "Content-Type": "application/json",
    }

def obtener_estado_release(ado_org: str, ado_project: str, release_id: int, headers: dict):
    url = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/releases/{release_id}?api-version=7.1-preview.8"
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200 or response.text.strip().startswith("<!DOCTYPE"):
            return None
        return response.json()
    except Exception:
        return None

def resumir_intervencion_manual(ado_org: str, ado_project: str, release_id: int, env_id: int, headers: dict):
    url_list = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/releases/{release_id}/manualinterventions?api-version=7.1-preview.1"
    try:
        response = requests.get(url_list, headers=headers, timeout=10)
        if response.status_code != 200:
            return False
        interventions = response.json().get("value", [])
    except Exception:
        return False

    for mi in interventions:
        if mi["status"] == "pending" and mi["releaseEnvironment"]["id"] == env_id:
            print(f"   [DEBUG] 🛠️ Intervención detectada (ID: {mi['id']}). Aplicando Resume silencioso...")
            url_update = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/releases/{release_id}/manualinterventions/{mi['id']}?api-version=7.1-preview.1"
            body = {"status": "approved", "comments": ""}
            try:
                res = requests.patch(url_update, headers=headers, json=body, timeout=10)
                if res.status_code == 200:
                    print(f"--> 🎉 [MANUAL INTERVENTION] Etapa aprobada con éxito.")
                    return True
            except Exception:
                return False
    return False
