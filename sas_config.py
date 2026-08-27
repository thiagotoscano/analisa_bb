"""
Configuração SASPy do SASApp_ANL08.
"""

SAS_config_names = [
    "ANL08",
]

ANL08 = {
    "java": r"C:\ProgramData\Oracle\Java\javapath\java.EXE",
    "iomhost": "sasanlapp8.intranet.bb.com.br",
    "iomport": 8591,
    "encoding": "utf-8",
}

SAS_config_options = {
    "lock_down": True,
    "verbose": True,
}