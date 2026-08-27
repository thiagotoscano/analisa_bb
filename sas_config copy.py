# Configuracao SASPy para SASApp_ANL08 via IOM / Object Spawner.
# O host abaixo foi obtido do log da sessao SAS (SYSHOSTNAME).
# A porta 8591 corresponde ao Workspace/IOM do SASApp_ANL08.

SAS_config_names = ["ANL08_DIRETO"]

ANL08_DIRETO = {
    "java": "java",
    "iomhost": "sasanlapp8.intranet.bb.com.br",
    "iomport": 8591,
    "encoding": "utf-8",
}

SAS_config_options = {
    "lock_down": True,
    "verbose": True,
}
