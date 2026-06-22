from wmill import workflow, task_script

# Reference scripts by their Windmill paths
fase1 = task_script("f/azure_release_orchestrator/fase1_scan_iac")
fase2 = task_script("f/azure_release_orchestrator/fase2_approve_lead")
fase3 = task_script("f/azure_release_orchestrator/fase3_prod_deploy")
fase4 = task_script("f/azure_release_orchestrator/fase4_post_validation")

@workflow
async def main(azure_release_config: str, intervalo_monitoreo: int = 15):
    # 1. Run Fase 1 (Scan IaC)
    res_fase1 = await fase1(azure_release_config=azure_release_config, intervalo_monitoreo=intervalo_monitoreo)
    release_id = res_fase1["release_id"]
    
    # 2. Run Fase 2 (Approve Lead)
    res_fase2 = await fase2(azure_release_config=azure_release_config, release_id=release_id, intervalo_monitoreo=intervalo_monitoreo)
    
    # 3. Run Fase 3 (Prod Deploy)
    res_fase3 = await fase3(azure_release_config=azure_release_config, release_id=release_id, intervalo_monitoreo=intervalo_monitoreo)
    
    # 4. Run Fase 4 (Post Validation)
    res_fase4 = await fase4(azure_release_config=azure_release_config, release_id=release_id, intervalo_monitoreo=intervalo_monitoreo)
    
    return res_fase4
