# Artifact Integrity API + MCP

Servicio ligero para calcular y verificar hashes **SHA-256** de contenido en texto UTF-8. Combina una API REST construida con **FastAPI**, una interfaz web integrada y un servidor **Model Context Protocol (MCP)** montado en la misma aplicación.

<img width="1024" height="709" alt="verificadorhashes" src="https://github.com/user-attachments/assets/f427f793-168c-43d1-a6e7-6db3c56e1992" />


## Características

- **Cálculo y verificación SHA-256:** genera el digest hexadecimal en UTF-8 y lo compara opcionalmente contra un hash esperado (`true`, `false` o `null`).
- **Interfaz web integrada:** disponible en `/` con indicador de estado en tiempo real, validación de coincidencia y copia rápida al portapapeles.
- **API REST documentada:** endpoints JSON con validación mediante Pydantic y documentación interactiva en `/docs`.
- **Servidor MCP:** expuesto en `/mcp` para integrar las herramientas de verificación con clientes compatibles con MCP.

## Raíz de artefactos MCP

La herramienta `inspect_artifact_file` solo lee archivos bajo `ARTIFACTS_DIR`. Por defecto, la raíz es `<raíz-del-proyecto>/artifacts`, sin depender del directorio actual desde el que se inicia Uvicorn. Configura `ARTIFACTS_DIR` para usar otra ubicación; puede ser una ruta absoluta o una ruta relativa a la raíz del proyecto.

```powershell
$env:ARTIFACTS_DIR = "D:\datos\artifacts"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

La carpeta configurada debe existir y ser legible por el proceso. Las rutas que resuelvan fuera de ella, incluidas las que atraviesan un enlace simbólico hacia el exterior, se rechazan.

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
├── requirements.txt        # Dependencias de ejecución
├── requirements-dev.txt    # Dependencias de desarrollo y pruebas
└── README.md
```
## Instalación y ejecución local

Requiere Python 3.11 o superior.

Clona el repositorio y entra en su directorio:

```bash
git clone https://github.com/irene06/app-artifact-integrity.git
cd app-artifact-integrity
```

### Windows (PowerShell)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Linux o macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Abre la interfaz en <http://127.0.0.1:8000/>.

Para una instalación de ejecución sin herramientas de desarrollo, instala solo las dependencias de `requirements.txt`:

```bash
python -m pip install -r requirements.txt
```

El manifiesto `requirements-dev.txt` incluye ese archivo, `pytest` y `httpx2` para ejecutar la suite:

```bash
python -m pytest -q
```

## Seguridad y despliegue

### Protecciones de solicitudes

La aplicación limita a **1 MiB (1.048.576 bytes)** el cuerpo de todas las solicitudes HTTP, incluidas las llamadas REST y MCP. Si se supera el límite, responde `413 Payload Too Large`. El límite se comprueba tanto contra `Content-Length` como mientras se recibe el cuerpo.

Las solicitudes a `POST /api/v1/hash/text` y todas las rutas `/mcp` tienen un máximo de **60 solicitudes por dirección IP en cualquier ventana móvil de 60 segundos**. Al superarlo, la aplicación responde `429 Too Many Requests` e incluye `Retry-After`.

El contador de frecuencia es local al proceso y mantiene un máximo de 10.000 direcciones IP en memoria. En despliegues con varios workers o réplicas, cada proceso mantiene su propio contador; por eso el proxy inverso debe aplicar también el límite centralizado. Estas medidas reducen abuso básico, pero no sustituyen la mitigación de denegación de servicio del proveedor de infraestructura.

### Ejecución local o en red privada

Para uso local, liga Uvicorn explícitamente a loopback:

```bash
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

La aplicación no implementa TLS ni autenticación. No publiques directamente el puerto de Uvicorn. Si se habilita acceso desde una red privada, restringe el tráfico con firewall o VPN y limita el acceso a clientes de confianza.

### Exposición a Internet

Coloca un proxy inverso delante de Uvicorn y configura:

- Terminación TLS con un certificado válido, redirección de HTTP a HTTPS y protocolos TLS modernos.
- Autenticación para `/api/v1/hash/text` y `/mcp` (por ejemplo, identidad corporativa o una clave de API gestionada por el proxy). Protege también `/docs` y `/openapi.json` si no deben ser públicos.
- Límite de cuerpo de 1 MiB y limitación centralizada de 60 solicitudes por minuto y dirección IP; añade límites de conexión, tiempos de espera y registro de solicitudes.
- Acceso de red al puerto de Uvicorn solo desde el proxy.

Si Uvicorn necesita leer la IP original para el límite local, activa las cabeceras de proxy y confía únicamente en la dirección IP del proxy, por ejemplo `--proxy-headers --forwarded-allow-ips=127.0.0.1` cuando el proxy corre en el mismo host. En contenedores, sustituye ese valor por la dirección interna real del proxy. No confíes en cabeceras de IP reenviada procedentes directamente de Internet ni uses `*` como lista de proxies confiables.
