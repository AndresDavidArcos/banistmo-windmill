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
    intervencion_fase2_hecha = False
    
    # Obtener el mapeo inicial de IDs de entornos
    while True:
        release_data = utils.obtener_estado_release(ado_org, ado_project, release_id, headers)
        if release_data:
            stages_dict = {s["name"]: s["id"] for s in release_data.get("environments", [])}
            break
        time.sleep(intervalo_monitoreo)
        
    print("⏳ [FASE 2/4] Esperando Intervención Manual en APPROV-LEAD...")
    while True:
        release_data = utils.obtener_estado_release(ado_org, ado_project, release_id, headers)
        if not release_data:
            time.sleep(intervalo_monitoreo)
            continue
            
        stages = {s["name"]: s["status"] for s in release_data.get("environments", [])}
        status_approv = stages.get("APPROV-LEAD")
        print(f"🔄 Monitoreo FASE 2 -> APPROV-LEAD: {status_approv}")
        
        if status_approv == "inProgress" and not intervencion_fase2_hecha:
            intervencion_fase2_hecha = utils.resumir_intervencion_manual(ado_org, ado_project, release_id, stages_dict.get("APPROV-LEAD"), headers)
        
        if status_approv == "succeeded":
            print("✅ FASE 2 Completada: Intervención manual aprobada.\n")
            break
        time.sleep(intervalo_monitoreo)
        
    return {"release_id": release_id}
