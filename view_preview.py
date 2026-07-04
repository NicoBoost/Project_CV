import os
import tempfile
import webbrowser
import importlib.util

r"""
Utility: genera la vista previa HTML y la abre en el navegador.
Ejecutar desde la raíz del proyecto con el venv activo:

powershell> .\vnv\Scripts\Activate.ps1
python view_preview.py

Esto no enviará correos — la función `enviar_notificacion` devuelve el HTML y lo abrimos localmente.
"""


def load_module_from_path(path):
    spec = importlib.util.spec_from_file_location('ne_module', path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


if __name__ == '__main__':
    mod_path = os.path.join(os.path.dirname(__file__), 'notificador_empleos', 'notificador_empleos.py')
    mod = load_module_from_path(mod_path)
    html = mod.tarea_diaria()
    if not html:
        print('No se generó HTML de previsualización.')
    else:
        fd, path = tempfile.mkstemp(suffix='.html', prefix='preview_')
        os.close(fd)
        with open(path, 'w', encoding='utf-8') as f:
            f.write(html)
        print(f'Abrir vista previa en el navegador: {path}')
        webbrowser.open('file://' + os.path.abspath(path))
