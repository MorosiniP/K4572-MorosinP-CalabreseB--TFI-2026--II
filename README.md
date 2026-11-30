# K4572-MorosinP-CalabreseB--TFI-2026--II
## Simulador de Control: Sistema de Asistencia para Mantenimiento de Carril (Lane Assist — VW Golf VII)

**Universidad Tecnológica Nacional — Facultad Regional Buenos Aires (UTN-FRBA)**  
**Materia:** Tecnologías de Automatización (Bloque Temático: Teoría de Control)  
**Curso:** K-4572  
**Docente:** Ing. Omar Oscar Civale  
**Integrantes:**
* Calabrese, Bruno
* Morosini, Pablo

---

## 1. Links de Acceso (Código y Tablero Interactivo)

* **Repositorio de Código Fuente (GitHub):** https://github.com/MorosiniP/K4572-MorosinP-CalabreseB--TFI-2026--II.git
* **Tablero de Control Interactivo en Vivo (Web App):** `https://k4572-pablo-bruno-tfi-2026.streamlit.app/`
* **Archivo principal de la simulación:** `app.py`

---

## 2. Instrucciones de Acceso y Ejecución

### Opción A: Acceso directo vía Web (Recomendado para evaluación)
1. Ingresar al enlace del **Tablero de Control Interactivo** indicado en la sección 1 desde cualquier navegador web.
2. Utilizar el panel lateral izquierdo (**Parámetros de Operación**) para ajustar las variables del sistema o presionar **Restaurar Caso 1 (Nominal)** para cargar los valores de referencia de la cátedra.

### Opción B: Ejecución en entorno local
1. Descargar e instalar **Python 3.14 o superior** desde su sitio oficial ([python.org/downloads](https://www.python.org/downloads/)), asegurándose de marcar la opción **Add Python to PATH** durante la instalación.
   
2. Clonar el repositorio:
   ```bash
   git clone https://github.com/MorosiniP/K4572-MorosinP-CalabreseB--TFI-2026--II.git
   cd K4572-MorosinP-CalabreseB--TFI-2026--II
   ```
3. Instalar las dependencias (`numpy`, `matplotlib`, `plotly`, `streamlit`):
   ```bash
   pip install -r requirements.txt
   ```
4. Ejecutar la aplicación:
   ```bash
   streamlit run app.py
   ```
