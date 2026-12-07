artifact-integrity-mcp/
├── app/
│   ├── __init__.py
│   ├── main.py          # App FastAPI + montaje del servidor MCP
│   ├── integrity.py     # Lógica pura de hashing SHA-256 y verificación
│   └── mcp_server.py    # Definición de tools y resources MCP
├── tests/
│   └── test_integrity.py
├── requirements.txt
└── README.md