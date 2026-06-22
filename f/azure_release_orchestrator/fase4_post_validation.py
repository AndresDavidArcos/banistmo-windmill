import base64
import time
import requests
import wmill
import json
import f.azure_release_orchestrator.utils as utils


def main(azure_release_config: str, release_id: int, intervalo_monitoreo: int = 15):
    config = json.loads(azure_release_config)
    ado_org = config["ado_org"]
    ado_project = config["ado_project"]
    
    headers = utils.obtener_auth_headers()
    intervencion_fase4_hecha = False
    
    # Obtener el mapeo inicial de IDs de entornos
    while True:
        release_data = utils.obtener_estado_release(ado_org, ado_project, release_id, headers)
        if release_data:
            stages_dict = {s["name"]: s["id"] for s in release_data.get("environments", [])}
            break
        time.sleep(intervalo_monitoreo)
        
    print("⏳ [FASE 4/4] Esperando Validación Final (POST-DEPLOY-VALIDATION)...")
    while True:
        release_data = utils.obtener_estado_release(ado_org, ado_project, release_id, headers)
        if not release_data:
            time.sleep(intervalo_monitoreo)
            continue
            
        stages = {s["name"]: s["status"] for s in release_data.get("environments", [])}
        status_val = stages.get("POST-DEPLOY-VALIDATION")
        print(f"🔄 Monitoreo FASE 4 -> POST-DEPLOY-VALIDATION: {status_val}")
        
        if status_val == "inProgress" and not intervencion_fase4_hecha:
            intervencion_fase4_hecha = utils.resumir_intervencion_manual(ado_org, ado_project, release_id, stages_dict.get("POST-DEPLOY-VALIDATION"), headers)
        
        if status_val == "succeeded":
            print("🎉 ¡Pipeline Vultracker completado exitosamente en su totalidad!")
            return {"status": "success", "release_id": release_id}
        time.sleep(intervalo_monitoreo)
