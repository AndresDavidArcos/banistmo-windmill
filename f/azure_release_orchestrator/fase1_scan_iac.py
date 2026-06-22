import base64
import time
import requests
import wmill
import json


def obtener_auth_headers():
    pat_token = wmill.get_variable("f/azure_release_orchestrator/banistmo_devops").strip()
    user_pass = f":{pat_token}"
    b64_encoded = base64.b64encode(user_pass.encode("utf-8")).decode("utf-8")
    return {
        "Authorization": f"Basic {b64_encoded}",  
        "Content-Type": "application/json",
    }

def crear_nueva_release(ado_org: str, ado_project: str, definition_id: int, headers: dict):
    url = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/releases?api-version=7.1-preview.8"
    body = {
        "definitionId": definition_id,
        "artifacts": [],
        "description": "Despliegue autónomo lanzado por el agente de control de Windmill (Fase 1).",
    }
    response = requests.post(url, headers=headers, json=body)
    if response.text.strip().startswith("<!DOCTYPE"):
        raise Exception("💥 [ERROR] El PAT fue rechazado por Azure DevOps (Redirect a Sign-In).")
    if response.status_code in [200, 201]:
        release_data = response.json()
        print(f"🚀 ¡Release '{release_data['name']}' creado con éxito! (ID: {release_data['id']})")
        return release_data["id"]
    else:
        raise Exception(f"💥 [ERROR API] HTTP {response.status_code} | {response.text}")

def obtener_estado_release(ado_org: str, ado_project: str, release_id: int, headers: dict):
    url = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/releases/{release_id}?api-version=7.1-preview.8"
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200 or response.text.strip().startswith("<!DOCTYPE"):
            return None
        return response.json()
    except Exception:
        return None

def main(azure_release_config: str, intervalo_monitoreo: int = 15):
    config = json.loads(azure_release_config)
    ado_org = config["ado_org"]
    ado_project = config["ado_project"]
    definition_id = config["definition_id"]
    
    headers = obtener_auth_headers()
    release_id = crear_nueva_release(ado_org, ado_project, definition_id, headers)
    
    print("Supervisión de PROD-SCAN-IAC iniciada.\n")
    while True:
        release_data = obtener_estado_release(ado_org, ado_project, release_id, headers)
        if not release_data:
            time.sleep(intervalo_monitoreo)
            continue
            
        stages = {s["name"]: s["status"] for s in release_data.get("environments", [])}
        status_scan = stages.get("PROD-SCAN-IAC")
        print(f"🔄 Monitoreo FASE 1 -> PROD-SCAN-IAC: {status_scan}")
        
        if status_scan in ["rejected", "failed"]:
            raise Exception("❌ Proceso abortado: Fallas encontradas en el escaneo de Checkov.")
        if status_scan == "succeeded":
            print("✅ FASE 1 Completada: Escaneo de seguridad aprobado.\n")
            break
        time.sleep(intervalo_monitoreo)
        
    return {"release_id": release_id}
