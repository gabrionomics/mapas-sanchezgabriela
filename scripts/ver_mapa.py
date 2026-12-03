"""Abre un mapa o el tablero en el navegador a través de un servidor local.

Si el HTML se abre con doble clic (file://), el navegador no envía la cabecera
Referer y OpenStreetMap bloquea el fondo con un error 403. Desde http://localhost
sí la envía.

Uso: python ver_mapa.py [página]   (por defecto, mapas/mapa1_puntos.html)
"""

import sys
import webbrowser
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
MAPA = "mapas/mapa1_puntos.html"


class SoloPaginas(SimpleHTTPRequestHandler):
    """Entrega index.html y la carpeta mapas/; nada más del repositorio."""

    def send_head(self):
        ruta = Path(self.translate_path(self.path)).resolve()
        if ruta != RAIZ / "index.html" and RAIZ / "mapas" not in ruta.parents:
            self.send_error(404)
            return None
        return super().send_head()


def crear_servidor():
    """Servidor que solo atiende a esta computadora, en un puerto libre."""
    manejador = partial(SoloPaginas, directory=str(RAIZ))
    return ThreadingHTTPServer(("127.0.0.1", 0), manejador)


def main():
    pagina = sys.argv[1] if len(sys.argv) > 1 else MAPA
    with crear_servidor() as servidor:
        url = f"http://localhost:{servidor.server_port}/{pagina}"
        print(f"Página disponible en {url}")
        print("Deja esta ventana abierta mientras la usas. Para salir: Ctrl+C")
        webbrowser.open(url)
        try:
            servidor.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
