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

def obtener_estado_release(ado_org: str, ado_project: str, release_id: int, headers: dict):
    url = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/releases/{release_id}?api-version=7.1-preview.8"
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code != 200 or response.text.strip().startswith("<!DOCTYPE"):
            return None
        return response.json()
    except Exception:
        return None

def diagnostico_y_aprobacion_failsafe(ado_org: str, ado_project: str, release_id: int, headers: dict):
    # 🕵️ STEP 1: Consultamos TODO lo relacionado con aprobaciones para este release_id sin filtros de estado
    url = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/approvals?releaseIdsFilter={release_id}&api-version=7.1-preview.3"
    
    print("\n🔍 --- [INICIO DEBUGGING DE APROBACIONES] ---")
    try:
        response = requests.get(url, headers=headers, timeout=10)
        print(f"[DEBUG GET] HTTP Status: {response.status_code}")
        
        if response.status_code != 200:
            print(f"💥 [ERROR GET] No se pudo listar aprobaciones. Body: {response.text}")
            return False
            
        raw_data = response.json()
        approvals = raw_data.get("value", [])
        
        # Printeamos el JSON crudo formateado para inspeccionar la estructura real en la consola
        print("[DEBUG CRUDO] JSON devuelto por Azure DevOps:")
        print(json.dumps(raw_data, indent=2))
        
    except Exception as e:
        print(f"💥 [EXCEPCIÓN GET]: Fallo crítico de red consultando approvals: {e}")
        return False

    if not approvals:
        print("⚠️ [DEBUG] La lista 'value' llegó completamente vacía. Azure DevOps no reporta aprobaciones asignadas.")
        return False

    # 🕵️ STEP 2: Intentamos romper la secuencia firmando lo que encontremos
    for app in approvals:
        approval_id = app.get("id")
        env_name = app.get("releaseEnvironment", {}).get("name")
        status_app = app.get("status")
        app_type = app.get("approvalType")
        
        print(f"\n👉 Evaluando Item -> ID: {approval_id} | Stage: {env_name} | Estado Actual: {status_app} | Tipo: {app_type}")
        
        # Filtro laxo: Si es de PROD-DEPLOY y no está aprobado aún, le tiramos el PATCH
        if env_name == "PROD-DEPLOY" and status_app in ["pending", "unassigned"]:
            print(f"🚀 [EJECUCIÓN] Intentando firmar de forma directa el Approval ID: {approval_id}...")
            
            url_update = f"https://vsrm.dev.azure.com/{requests.utils.quote(ado_org)}/{requests.utils.quote(ado_project)}/_apis/release/approvals/{approval_id}?api-version=7.1-preview.3"
            
            body = {
                "status": "approved",
                "comments": "Firma automatizada desde Windmill con privilegios DevOpsAdmins."
            }
            
            try:
                res = requests.patch(url_update, headers=headers, json=body, timeout=10)
                print(f"[DEBUG PATCH] HTTP Status: {res.status_code}")
                print(f"[DEBUG PATCH RES] Body: {res.text}")
                
                if res.status_code in [200, 201]:
                    print(f"--> 🎉 [ÉXITO TRÁMITE] ¡PATCH aceptado por el servidor!")
                    return True
                else:
                    print(f"❌ [API RECHAZO] Azure DevOps rechazó la firma. Revisa el mensaje de arriba.")
            except Exception as e:
                print(f"💥 [EXCEPCIÓN PATCH]: {e}")
                
    print("❌ --- [FIN DEBUGGING: No se concretó ninguna firma] ---\n")
    return False

def main(azure_release_config: str, release_id: int, intervalo_monitoreo: int = 15):
    config = json.loads(azure_release_config)
    ado_org = config["ado_org"]
    ado_project = config["ado_project"]
    
    headers = obtener_auth_headers()
    compuerta_liberada = False
    
    print("⏳ [FASE 3/4] Foco en PROD-DEPLOY. Iniciando diagnóstico de compuertas...")
    while True:
        release_data = obtener_estado_release(ado_org, ado_project, release_id, headers)
        if not release_data:
            time.sleep(intervalo_monitoreo)
            continue
            
        environments = release_data.get("environments", [])
        stages = {s["name"]: s["status"] for s in environments}
        status_deploy = stages.get("PROD-DEPLOY")
        
        print(f"🔄 Monitoreo FASE 3 -> PROD-DEPLOY: {status_deploy} | Liberada Localmente: {compuerta_liberada}")
        
        if status_deploy in ["rejected", "failed"]:
            raise Exception("❌ Proceso abortado: Error crítico detectado en el pipeline de Azure.")
        
        if status_deploy != "succeeded" and not compuerta_liberada:
            compuerta_liberada = diagnostico_y_aprobacion_failsafe(ado_org, ado_project, release_id, headers)
        
        if status_deploy == "succeeded":
            print("✅ FASE 3 Completada: Despliegue en AWS exitoso.\n")
            break
            
        time.sleep(intervalo_monitoreo)
        
    return {"release_id": release_id}
