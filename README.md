# Artifact Integrity API + MCP

Servicio ligero para calcular y verificar hashes **SHA-256** de contenido en texto UTF-8. Combina una API REST construida con **FastAPI**, una interfaz web integrada y un servidor **Model Context Protocol (MCP)** montado en la misma aplicación.

<img width="1024" height="709" alt="verificadorhashes" src="https://github.com/user-attachments/assets/f427f793-168c-43d1-a6e7-6db3c56e1992" />
![Interfaz web de Artifact Integrity](docs/preview.png)

## Características

- **Cálculo y verificación SHA-256:** genera el digest hexadecimal en UTF-8 y lo compara opcionalmente contra un hash esperado (`true`, `false` o `null`).
- **Interfaz web integrada:** disponible en `/` con indicador de estado en tiempo real, validación de coincidencia y copia rápida al portapapeles.
- **API REST documentada:** endpoints JSON con validación mediante Pydantic y documentación interactiva en `/docs`.
- **Servidor MCP:** expuesto en `/mcp` para integrar las herramientas de verificación con clientes compatibles con MCP.

## Estructura del proyecto

```text
app-artifact-integrity/
├── app/
│   ├── static/
│   │   └── index.html      # Interfaz web
│   ├── integrity.py        # Lógica de hashing y comparación SHA-256
│   ├── main.py             # Aplicación FastAPI, rutas REST y montaje MCP
│   └── mcp_server.py       # Definición del servidor FastMCP
├── tests/                  # Suite de pruebas con pytest
├── .vscode/mcp.json        # Configuración local de cliente MCP
└── README.md
## Instalación y ejecución local : Clona el repositorio y entra en la carpeta:Bash git clone [https://github.com/irene06/app-artifact-integrity.git](https://github.com/irene06/app-artifact-integrity.git)
cd app-artifact-integrity
Crea y activa el entorno virtual:Bash python -m venv .venv
# En Git Bash (Windows):
source .venv/Scripts/activate
# En Linux / macOS:
source .venv/bin/activate
Instala las dependencias:Bash pip install -r requirements.txt
(Si aún no generaste requirements.txt, puedes crearlo con pip freeze > requirements.txt.)
Inicia el servidor:Bash python -m uvicorn app.main:app --reload
Abre la aplicación:
Interfaz web: http://127.0.0.1:8000/
Pruebas Para ejecutar la suite de tests automatizados:Bash pytest
