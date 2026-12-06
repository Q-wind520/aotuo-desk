# -*- mode: python ; coding: utf-8 -*-
a = Analysis(
    ['sidecar_entry.py'],
    pathex=['.'],
    hiddenimports=[
        'uvicorn.logging',
        'uvicorn.loops.auto',
        'uvicorn.loops.asyncio',
        'uvicorn.protocols.http.auto',
        'uvicorn.protocols.http.h11_impl',
        'uvicorn.protocols.websockets.auto',
        'uvicorn.protocols.websockets.websockets_impl',
        'uvicorn.lifespan.on',
        'keyring.backends.file',
        'keyring.backends.SecretService',
    ],
    excludes=[],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    name='exam-sidecar',
    console=True,
    upx=False,
)
