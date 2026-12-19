import time
from collections import deque
import streamlit as st
import numpy as np
import matplotlib.pyplot as plt
try:
    import plotly.graph_objects as go
    from plotly.subplots import make_subplots
    PLOTLY_DISPONIBLE = True
except ImportError:
    PLOTLY_DISPONIBLE = False

# Configuración de página
st.set_page_config(
    page_title="Simulador Lane Assist - VW Golf VII",
    layout="wide"
)

# --- ESTILOS CSS COMPACTOS (Optimizado para que todo entre en una sola pantalla) ---
st.markdown("""
<style>
/* Reducir márgenes superiores e inferiores del contenedor principal */
.block-container {
    padding-top: 0.8rem !important;
    padding-bottom: 0.5rem !important;
    padding-left: 1.8rem !important;
    padding-right: 1.8rem !important;
    max-width: 100% !important;
}

/* Header compacto en una sola línea elegante */
.header-container {
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1.5px solid #e2e8f0;
    padding-bottom: 4px;
    margin-bottom: 8px;
}
.header-title {
    font-size: 1.25rem !important;
    font-weight: 700 !important;
    color: #1e3a8a;
    margin: 0 !important;
}
.header-meta {
    font-size: 0.80rem !important;
    color: #475569;
}

/* Tarjetas de métricas compactas con alto contraste garantizado (números en negro puro) */
.metrics-grid {
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 10px;
    margin-bottom: 6px;
}
.metric-card {
    background-color: #ffffff;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 8px 12px;
    box-shadow: 0 1px 2px rgba(0, 0, 0, 0.06);
}
.metric-label {
    font-size: 0.76rem;
    font-weight: 600;
    color: #334155 !important;
    margin-bottom: 2px;
}
.metric-value {
    font-size: 1.22rem;
    font-weight: 800;
    color: #000000 !important;
    line-height: 1.25;
}
.metric-delta {
    font-size: 0.72rem;
    font-weight: 500;
    color: #334155 !important;
    margin-top: 2px;
}

/* Barra de Flags (Hitos de régimen estable y cruce por cero) */
.flags-bar {
    display: grid;
    grid-template-columns: repeat(2, 1fr);
    gap: 10px;
    margin-bottom: 8px;
}
.flag-pill {
    display: flex;
    align-items: center;
    justify-content: space-between;
    border-radius: 6px;
    padding: 6px 12px;
    font-size: 0.80rem;
    font-weight: 600;
    border: 1px solid #cbd5e1;
    background-color: #f8fafc;
    color: #334155 !important;
}
.flag-pill.flag-ok-ss {
    background-color: #dcfce7;
    border-color: #86efac;
    color: #14532d !important;
}
.flag-pill.flag-ok-zero {
    background-color: #e0f2fe;
    border-color: #7dd3fc;
    color: #0c4a6e !important;
}
.flag-badge {
    font-weight: 800;
    color: #000000 !important;
}

/* Alerta institucional de falla por perturbación infinita (rojo) */
.falla-banner {
    background-color: #fef2f2;
    border: 2px solid #dc2626;
    border-left: 6px solid #991b1b;
    border-radius: 6px;
    padding: 8px 14px;
    margin-bottom: 8px;
    color: #7f1d1d !important;
    font-size: 0.84rem;
    font-weight: 600;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.falla-banner strong {
    color: #991b1b !important;
    font-weight: 800;
}

/* Alerta institucional de falla de guiado / inestabilidad en perturbación acotada (ámbar) */
.falla-banner-guiado {
    background-color: #fffbeb;
    border: 2px solid #d97706;
    border-left: 6px solid #b45309;
    border-radius: 6px;
    padding: 8px 14px;
    margin-bottom: 8px;
    color: #78350f !important;
    font-size: 0.84rem;
    font-weight: 600;
    display: flex;
    justify-content: space-between;
    align-items: center;
}
.falla-banner-guiado strong {
    color: #92400e !important;
    font-weight: 800;
}

/* Reducir espacio entre elementos */
div[data-testid="stVerticalBlock"] > div {
    gap: 0.4rem !important;
}
</style>
""", unsafe_allow_html=True)

# --- CONSTANTES FÍSICAS DEL SISTEMA (VW Golf VII - SSP 516) ---
L_wb = 2.637          # Distancia entre ejes VW Golf VII [m]
tau_act = 0.08        # Constante de tiempo actuador EPS J500 + V187 [s]
torque_max = 2.5      # Saturación par EPS [Nm]
tau_cam = 0.04        # Retardo cámara R242 [s]
dt = 0.01             # Paso de integración: 10 ms
MAX_SAMPLES = 180_000  # Límite de seguridad (~30 min de tiempo simulado)

# --- TIPOS DE PERTURBACIÓN EXTERNA ---
TIPOS_PERTURBACION = [
    "Viento lateral (Crosswinds)",
    "Peralte o pendiente transversal de la calzada",
    "Irregularidades del asfalto",
    "Viento Acelerado",
]

# --- VALORES NOMINALES POR DEFECTO (CASO 1) ---
VALORES_CASO_1 = {
    "vx_kmh": 90.0,
    "tipo_pert": "Viento lateral (Crosswinds)",
    "amp_pert": 0.45,
    "slider_pert": 0.45,
    "t_inicio": 2.0,
    "t_fin": 5.0,
    "dt_d": 0.01,
    "dt_i": 0.03,
    "Kp1": 0.25,
    "Kp2": 1.8,
    "Kp3": 2.6,
    "Ki": 0.25,
    "Kd": 1.1,
    "banda_muerta": 0.08,
    "T_total": 5.0,
    "transitorio_arranque": True,
}

# Inicializar session_state si no existe o si cambió de versión
for k, v in VALORES_CASO_1.items():
    if k not in st.session_state:
        st.session_state[k] = v

if st.session_state["tipo_pert"] not in TIPOS_PERTURBACION:
    st.session_state["tipo_pert"] = VALORES_CASO_1["tipo_pert"]

if "sim_running" not in st.session_state:
    st.session_state["sim_running"] = True


def crear_estado_simulacion() -> dict:
    delay_steps = int(round(tau_cam / dt))
    # Pequeña condición inicial de orientación (encendido/acople del vehículo al carril)
    # para reflejar la oscilación del estado transitorio inicial antes de la perturbación.
    usar_arranque = bool(st.session_state.get("transitorio_arranque", True))
    psi_inicial = 0.035 if usar_arranque else 0.0
    return {
        "k_step": 0,
        "y_k": 0.0,
        "psi_k": psi_inicial,
        "delta_k": 0.0,
        "integral_e": 0.0,
        "error_prev_d": 0.0,
        "desvio_max": 0.0,
        "torque_pico": 0.0,
        "termino_i": 0.0,
        "termino_d": 0.0,
        "t_ultimo_i": 0.0,
        "t_ultimo_d": 0.0,
        "cont_i": 0.0,
        "cont_d": 0.0,
        "y_delay_buf": deque([0.0] * (delay_steps + 1), maxlen=delay_steps + 1),
        "rng_asfalto": np.random.default_rng(42),
        "t": [],
        "r": [],       # Señal de referencia theta_i(t) = 0.0 m
        "y": [],       # Posición real theta_o(t) [m]
        "y_fb": [],    # Señal de retroalimentación medida por cámara R242 [m]
        "e": [],       # Señal de error e(t) [m]
        "u_ctrl": [],  # Señal de salida del controlador PID (antes de saturación) [Nm]
        "u": [],       # Torque corrector EPS saturado u(t) [Nm]
        "p": [],       # Perturbación externa p(t)
        "hubo_desvio": False,
        "flag_ss_t": None,
        "flag_ss_err": None,
        "flag_zero_t": None,
        "pasos_divergencia": 0,
        "flag_falla_t": None,
        "falla_tipo": None,      # "infinita" | "guiado"
        "falla_motivo": None,
        "falla_desborde": False,
    }


def reiniciar_simulacion(correr: bool = True):
    st.session_state["sim_state"] = crear_estado_simulacion()
    st.session_state["sim_running"] = correr
    st.session_state.pop("ventana_inicio_slider", None)
    st.session_state.pop("ver_todo_chk", None)
    st.session_state["grafico_detalle_sel"] = "Todos (7)"
    st.session_state["modo_comparar_2"] = False


def pausar_simulacion():
    st.session_state["sim_running"] = False
    st.session_state["ver_todo_chk"] = False
    st.session_state["ventana_inicio_slider"] = 0.0
    st.session_state["grafico_detalle_sel"] = "Todos (7)"
    st.session_state["modo_comparar_2"] = False


def reanudar_simulacion():
    st.session_state["sim_running"] = True
    st.session_state["grafico_detalle_sel"] = "Todos (7)"
    st.session_state["modo_comparar_2"] = False


def restaurar_caso_1():
    for k, v in VALORES_CASO_1.items():
        st.session_state[k] = v
    reiniciar_simulacion(correr=True)


# Callbacks para sincronizar slider y number_input de perturbación
def sync_num_to_slider():
    st.session_state["slider_pert"] = float(np.clip(st.session_state["amp_pert"], -3.0, 3.0))


def sync_slider_to_num():
    st.session_state["amp_pert"] = st.session_state["slider_pert"]


# --- BARRA LATERAL: TABLERO DE CONTROL ---
st.sidebar.markdown("### Control de Simulación")
col_btn1, col_btn2 = st.sidebar.columns(2)
col_btn1.button("Reanudar", on_click=reanudar_simulacion, use_container_width=True)
col_btn2.button("Frenar", on_click=pausar_simulacion, use_container_width=True)
st.sidebar.button(
    "Reiniciar desde t = 0",
    on_click=lambda: reiniciar_simulacion(correr=True),
    use_container_width=True
)
st.sidebar.button(
    "Restaurar Caso 1 (Nominal)",
    help="Restablece todos los parámetros por defecto de la cátedra para el Caso 1 (Nominal).",
    on_click=restaurar_caso_1,
    use_container_width=True
)

st.sidebar.header("Parámetros de Operación")

vx_kmh = st.sidebar.number_input(
    "Velocidad longitudinal [km/h] (teclado)",
    min_value=0.0,
    max_value=220.0,
    step=5.0,
    key="vx_kmh"
)
vx = vx_kmh / 3.6  # Conversión a m/s

if vx_kmh < 65:
    st.sidebar.warning("Velocidad < 65 km/h: En el vehículo real (SSP 516), el sistema pasa a estado PASIVO.")

transitorio_arranque = st.sidebar.checkbox(
    "Mostrar transitorio inicial de arranque",
    key="transitorio_arranque",
    help="Refleja la pequeña oscilación inicial al encender y acoplar el vehículo al carril antes de la perturbación."
)

st.sidebar.subheader("Perturbaciones Externas")
tipo_pert = st.sidebar.selectbox(
    "Tipo de perturbación",
    TIPOS_PERTURBACION,
    key="tipo_pert"
)

descripciones_pert = {
    "Viento lateral (Crosswinds)": "Ráfaga lateral temporal (pulso) entre t inicio y t fin, o sostenida si t fin queda vacío.",
    "Peralte o pendiente transversal de la calzada": "Inclinación lateral constante (escalón) a partir de t inicio.",
    "Irregularidades del asfalto": "Baches y ondulaciones de la calzada con vibraciones a partir de t inicio.",
    "Viento Acelerado": "Ráfaga lateral creciente (parábola) a partir de t inicio; sin t fin crece hacia infinito (falla).",
}
st.sidebar.caption(descripciones_pert[tipo_pert])

# Entrada numérica exacta + slider sincronizados
amp_pert = st.sidebar.number_input(
    "Intensidad de perturbación (teclado)",
    step=0.05,
    format="%.3f",
    key="amp_pert",
    on_change=sync_num_to_slider
)
amp_slider = st.sidebar.slider(
    "Ajuste rápido intensidad",
    min_value=-3.0,
    max_value=3.0,
    step=0.05,
    key="slider_pert",
    on_change=sync_slider_to_num
)

es_peralte = (tipo_pert == "Peralte o pendiente transversal de la calzada")
col_t1, col_t2 = st.sidebar.columns(2)
t_inicio = col_t1.number_input(
    "t inicio [s]",
    min_value=0.0,
    step=0.5,
    key="t_inicio"
)
t_fin = col_t2.number_input(
    "t fin [s] (vacío = ∞)",
    min_value=0.1,
    step=0.5,
    value=None,
    placeholder="Sin fin (∞)",
    key="t_fin",
    help="Deje vacío este campo para simular una perturbación permanente hacia infinito (replicar una falla)."
)
pert_sin_fin = (t_fin is None)
if pert_sin_fin:
    st.sidebar.caption("Modo falla / perturbación sostenida activo: sin instante de finalización (t fin → ∞).")

st.sidebar.subheader("Sintonización PID")
Kp1 = st.sidebar.number_input("Kp Nominal [Nm/m]", min_value=0.0, max_value=20.0, step=0.1, key="Kp1")
Kp2 = st.sidebar.number_input("Kp Moderado [Nm/m]", min_value=0.0, max_value=20.0, step=0.1, key="Kp2")
Kp3 = st.sidebar.number_input("Kp Intenso [Nm/m]", min_value=0.0, max_value=20.0, step=0.1, key="Kp3")
Ki = st.sidebar.number_input("Ki [Nm/(m·s)]", min_value=0.0, max_value=10.0, step=0.05, key="Ki")
Kd = st.sidebar.number_input("Kd [Nm·s/m]", min_value=0.0, max_value=10.0, step=0.1, key="Kd")

col_dt1, col_dt2 = st.sidebar.columns(2)
dt_i = col_dt1.number_input("dt Integral [s]", min_value=0.01, max_value=1.0, step=0.01, format="%.2f", key="dt_i")
dt_d = col_dt2.number_input("dt Derivativo [s]", min_value=0.01, max_value=1.0, step=0.01, format="%.2f", key="dt_d")

st.sidebar.subheader("Restricciones y Horizonte Temporal")
banda_muerta = st.sidebar.number_input(
    "Umbral de error admisible [m]",
    min_value=0.0,
    max_value=0.20,
    step=0.01,
    format="%.2f",
    key="banda_muerta"
)
simulacion_infinita = st.sidebar.checkbox("Simulación infinita (continua)", value=True)
T_total = st.sidebar.number_input(
    "Ventana de tiempo visible [s]" if simulacion_infinita else "Horizonte temporal T_total [s]",
    min_value=2.0,
    max_value=40.0,
    step=1.0,
    key="T_total"
)

# Opciones de visualización y control de reproducción en la barra lateral
st.sidebar.subheader("Visualización y Evolución Temporal")
animar_evolucion = st.sidebar.checkbox(
    "Animar evolución en el tiempo",
    value=True,
    disabled=simulacion_infinita
)
velocidad_anim = st.sidebar.select_slider(
    "Velocidad de evolución:",
    options=["Muy lenta", "Lenta", "Normal", "Rápida"],
    value="Lenta",
    disabled=not (animar_evolucion or simulacion_infinita)
)

tamano_graf = st.sidebar.radio(
    "Tamaño de gráficas:",
    ["Ajustar a pantalla (Compacta)", "Mediana", "Ampliada"],
    index=0
)
if tamano_graf == "Ajustar a pantalla (Compacta)":
    alto_fig = 7.8
elif tamano_graf == "Mediana":
    alto_fig = 9.8
else:
    alto_fig = 12.4

escala_y_pos = st.sidebar.radio(
    "Escala eje Y (Posición):",
    ["Automática (máximo detalle)", "Fija al carril (±0.36 m)"],
    index=0,
    help="En modo automático ajusta la escala vertical a la amplitud real de la curva para apreciar mejor el movimiento."
)
auto_y_pos = (escala_y_pos == "Automática (máximo detalle)")

pos_leyenda = st.sidebar.selectbox(
    "Ubicación de referencias (leyendas):",
    ["Exterior derecha (no tapa gráficos)", "Superior", "Ocultar"],
    index=0
)

# --- GESTIÓN DE ESTADO AL MODIFICAR PARÁMETROS ---
# En simulación infinita (continua), cambiar parámetros (ej. Ki, Kp, Kd, perturbación)
# NO reinicia el gráfico: se aplica a partir del instante actual al continuar/reanudar.
# Solo se reinicia al cambiar de modo (finito/infinito), al cambiar el arranque inicial,
# al modificar parámetros en modo finito, o al presionar "Reiniciar desde t = 0".
firma_estructura = (simulacion_infinita, transitorio_arranque)
firma_params = (
    vx_kmh, tipo_pert, amp_pert, t_inicio, t_fin,
    Kp1, Kp2, Kp3, Ki, Kd, banda_muerta, dt_d, dt_i,
    simulacion_infinita, transitorio_arranque
)
if "firma_params" not in st.session_state:
    st.session_state["firma_params"] = firma_params
    st.session_state["firma_estructura"] = firma_estructura
    if "sim_state" not in st.session_state:
        st.session_state["sim_state"] = crear_estado_simulacion()
else:
    cambio_estructura = (st.session_state.get("firma_estructura") != firma_estructura)
    cambio_params = (st.session_state["firma_params"] != firma_params)
    st.session_state["firma_estructura"] = firma_estructura
    st.session_state["firma_params"] = firma_params

    if cambio_estructura or (not simulacion_infinita and cambio_params):
        reiniciar_simulacion(correr=True)

if "sim_state" not in st.session_state:
    st.session_state["sim_state"] = crear_estado_simulacion()

sim = st.session_state["sim_state"]
delay_steps = int(round(tau_cam / dt))
t_fin_eff = None if pert_sin_fin else max(float(t_fin), t_inicio + 0.1)
t_min_ss = (t_inicio + 0.5) if (pert_sin_fin or es_peralte) else (t_fin_eff + 0.5)


def perturbacion_activa(t_actual: float) -> bool:
    if t_actual < t_inicio:
        return False
    if t_fin_eff is None:
        return True
    return t_actual <= t_fin_eff


def calcular_perturbacion(t_actual: float) -> float:
    if tipo_pert == "Viento lateral (Crosswinds)":
        return amp_pert if perturbacion_activa(t_actual) else 0.0
    if tipo_pert == "Peralte o pendiente transversal de la calzada":
        if pert_sin_fin:
            return amp_pert if (t_actual >= t_inicio) else 0.0
        return amp_pert if perturbacion_activa(t_actual) else 0.0
    if tipo_pert == "Irregularidades del asfalto":
        if perturbacion_activa(t_actual):
            tm = t_actual - t_inicio
            perfil = (
                0.65
                + 0.50 * np.sin(2.0 * np.pi * 1.6 * tm)
                + 0.35 * np.sin(2.0 * np.pi * 4.2 * tm)
                + 0.25 * float(sim["rng_asfalto"].normal(0.0, 1.0))
            )
            return amp_pert * perfil
        return 0.0
    if tipo_pert == "Viento Acelerado":
        if perturbacion_activa(t_actual):
            tm = t_actual - t_inicio
            return 0.15 * amp_pert * (tm ** 2)
        return 0.0
    return 0.0


def avanzar_paso():
    if len(sim["t"]) >= MAX_SAMPLES or sim.get("falla_desborde", False):
        return

    k_step = sim["k_step"]
    t_k = k_step * dt
    p_k = calcular_perturbacion(t_k)

    r_k = 0.0  # Valor de referencia deseado (centro de carril = 0 m)
    y_k = sim["y_k"]
    psi_k = sim["psi_k"]
    delta_k = sim["delta_k"]

    # Señal de retroalimentación medida por el sensor (cámara R242 con retardo tau_cam)
    y_medido = sim["y_delay_buf"][0]

    if k_step < delay_steps:
        e_k = 0.0
        u_raw = 0.0
        u_k = 0.0
    else:
        e_k = r_k - y_medido

        if abs(e_k) <= banda_muerta:
            Kp = Kp1
        elif abs(e_k) <= 0.15:
            Kp = Kp2
        else:
            Kp = Kp3

        # --- Acción Integral cada dt_i ---
        dt_real_i = t_k - sim["t_ultimo_i"]
        if dt_real_i >= (dt_i - 1e-9):
            sim["integral_e"] += e_k * dt_real_i
            sim["termino_i"] = Ki * sim["integral_e"]
            sim["t_ultimo_i"] = t_k

        # --- Acción Derivativa cada dt_d ---
        dt_real_d = t_k - sim["t_ultimo_d"]
        if dt_real_d >= (dt_d - 1e-9):
            derivada_e = (e_k - sim["error_prev_d"]) / dt_real_d
            sim["termino_d"] = Kd * derivada_e
            sim["error_prev_d"] = e_k
            sim["t_ultimo_d"] = t_k

        u_raw = float((Kp * e_k) + sim["termino_i"] + sim["termino_d"])
        u_k = float(np.clip(u_raw, -torque_max, torque_max))

    if t_k >= t_inicio and abs(y_k) >= 0.005:
        sim["hubo_desvio"] = True

    if sim["hubo_desvio"] and sim["flag_zero_t"] is None:
        e_anterior = sim["e"][-1] if sim["e"] else e_k
        cruzo_cero = (e_anterior * e_k <= 0.0) and (abs(e_anterior) > 0.001)
        if abs(e_k) <= 0.001 or cruzo_cero:
            sim["flag_zero_t"] = t_k

    # Detección de FALLA diferenciada: perturbación infinita vs. falla de guiado / inestabilidad
    if t_k >= t_inicio and sim["flag_falla_t"] is None:
        falla_sin_fin = (pert_sin_fin and abs(amp_pert) > 0.0)
        salio_carril = (abs(y_k) >= 0.30)
        no_estabiliza = (
            (not pert_sin_fin)
            and (t_fin_eff is not None)
            and (t_k >= t_fin_eff + 8.0)
            and (sim["flag_ss_t"] is None)
            and (abs(y_k) > 0.03)
        )

        if falla_sin_fin:
            sim["flag_falla_t"] = t_k
            sim["falla_tipo"] = "infinita"
            sim["falla_motivo"] = (
                f"Perturbación permanente sin finalización ({tipo_pert}, t fin → ∞): "
                "se replica una condición de falla continua desde t inicio."
            )
        elif salio_carril or no_estabiliza:
            sim["flag_falla_t"] = t_k
            sim["falla_tipo"] = "guiado"
            sim["falla_motivo"] = (
                "El vehículo salió del carril (±0,30 m) o el sistema no logra estabilizar."
            )

    sim["t"].append(t_k)
    sim["r"].append(r_k)
    sim["y"].append(y_k)
    sim["y_fb"].append(y_medido)
    sim["e"].append(e_k)
    sim["u_ctrl"].append(u_raw)
    sim["u"].append(u_k)
    sim["p"].append(p_k)

    sim["desvio_max"] = max(sim["desvio_max"], abs(y_k))
    sim["torque_pico"] = max(sim["torque_pico"], abs(u_k))

    if sim["flag_ss_t"] is None and sim["flag_falla_t"] is None and t_k >= t_min_ss and len(sim["y"]) >= 50:
        y_rec = sim["y"][-50:]
        var_paso = float(np.max(np.abs(np.diff(y_rec))))
        rango_rec = max(y_rec) - min(y_rec)
        if var_paso < 0.0005 and rango_rec < 0.003:
            sim["flag_ss_t"] = t_k
            sim["flag_ss_err"] = abs(e_k)

    d_delta = ((u_k * 0.035) - delta_k) / tau_act
    delta_next = delta_k + d_delta * dt

    d_psi = (vx / L_wb) * delta_k
    psi_next = psi_k + d_psi * dt

    dy = vx * psi_k + p_k * dt * 10.0
    y_next = y_k + dy * dt

    if not np.isfinite(y_next) or abs(y_next) > 1e4:
        sim["falla_desborde"] = True
        if sim["flag_falla_t"] is None:
            sim["flag_falla_t"] = t_k
            sim["falla_tipo"] = "infinita" if pert_sin_fin else "guiado"
            sim["falla_motivo"] = "Divergencia hacia infinito: desbordamiento numérico por inestabilidad del sistema."
        return

    sim["y_k"] = y_next
    sim["psi_k"] = psi_next
    sim["delta_k"] = delta_next
    sim["y_delay_buf"].append(y_next)
    sim["k_step"] = k_step + 1


# --- ENCABEZADO PRINCIPAL COMPACTO ---
st.markdown("""
<div class="header-container">
    <div class="header-title">Simulador de Control: Lane Assist (VW Golf VII)</div>
    <div class="header-meta"><strong>UTN - FRBA</strong> | Tecnologías de Automatización | Lazo Cerrado PID</div>
</div>
""", unsafe_allow_html=True)

# Contenedores dinámicos (Métricas -> Flags de régimen -> Aviso de falla -> Selector de detalle en pausa -> Gráficas)
metrics_placeholder = st.empty()
flags_placeholder = st.empty()
falla_placeholder = st.empty()
selector_placeholder = st.empty()
plot_placeholder = st.empty()


def render_metrics_and_flags(idx_fin: int, es_final_finito: bool = False):
    t_actual = sim["t"][idx_fin - 1]
    ess_actual = abs(sim["e"][idx_fin - 1])
    desvio_max = sim["desvio_max"]
    torque_pico = sim["torque_pico"]
    en_carril = desvio_max < 0.30
    en_falla = sim["flag_falla_t"] is not None
    falla_tipo = sim.get("falla_tipo")

    titulo_error = "Error Instantáneo e[kT]"
    delta_error = f"t = {t_actual:.1f} s | Ref: 0.00 m"

    if en_falla and falla_tipo == "infinita":
        estado_texto = "FALLA (Perturbación ∞)"
        estado_delta = f"Falla continua desde t = {sim['flag_falla_t']:.2f} s"
        estado_delta_color = "#b91c1c"
        estado_val_color = "#991b1b"
    elif en_falla:
        estado_texto = "FALLA DE GUIADO"
        estado_delta = f"Inestabilidad desde t = {sim['flag_falla_t']:.2f} s"
        estado_delta_color = "#b45309"
        estado_val_color = "#92400e"
    elif en_carril:
        estado_texto = "ESTABLE (En carril)"
        estado_delta = "Dentro de carril"
        estado_delta_color = "#15803d"
        estado_val_color = "#000000"
    else:
        estado_texto = "CRÍTICO (Pisa línea)"
        estado_delta = "Excede límite"
        estado_delta_color = "#b91c1c"
        estado_val_color = "#991b1b"

    metrics_placeholder.markdown(
        f"""
        <div class="metrics-grid">
            <div class="metric-card">
                <div class="metric-label">Desvío Lateral Máximo</div>
                <div class="metric-value" style="color:#000000 !important;">{desvio_max:.3f} m</div>
                <div class="metric-delta" style="color:#334155 !important;">Límite: ±0.30 m</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">{titulo_error}</div>
                <div class="metric-value" style="color:#000000 !important;">{ess_actual:.4f} m</div>
                <div class="metric-delta" style="color:#334155 !important;">{delta_error}</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Torque Máximo Aplicado</div>
                <div class="metric-value" style="color:#000000 !important;">{torque_pico:.2f} Nm</div>
                <div class="metric-delta" style="color:#334155 !important;">Tope: ±{torque_max:.1f} Nm</div>
            </div>
            <div class="metric-card">
                <div class="metric-label">Estado del Lazo</div>
                <div class="metric-value" style="color:{estado_val_color} !important;">{estado_texto}</div>
                <div class="metric-delta" style="color:{estado_delta_color} !important; font-weight:600;">{estado_delta}</div>
            </div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Barra de Flags (Estado Estable y Alcance del 0)
    if sim["flag_ss_t"] is not None:
        ss_class = "flag-pill flag-ok-ss"
        ss_texto = (
            f"<span><strong>Flag Estado Estable (e<sub>ss</sub>):</strong> Alcanzado</span>"
            f"<span class='flag-badge'>Instante t = {sim['flag_ss_t']:.2f} s</span>"
        )
    elif en_falla:
        ss_class = "flag-pill"
        ss_texto = (
            f"<span><strong>Flag Estado Estable (e<sub>ss</sub>):</strong> No alcanzado (Falla)</span>"
            f"<span class='flag-badge' style='color:#991b1b !important;'>Sistema divergente</span>"
        )
    else:
        ss_class = "flag-pill"
        ss_texto = (
            f"<span><strong>Flag Estado Estable (e<sub>ss</sub>):</strong> En transitorio</span>"
            f"<span class='flag-badge'>Aún no estabilizado</span>"
        )

    if sim["flag_zero_t"] is not None:
        zero_class = "flag-pill flag-ok-zero"
        zero_texto = (
            f"<span><strong>Flag Error en Cero (e = 0):</strong> Logrado</span>"
            f"<span class='flag-badge'>Instante t = {sim['flag_zero_t']:.2f} s</span>"
        )
    else:
        zero_class = "flag-pill"
        zero_texto = (
            f"<span><strong>Flag Error en Cero (e = 0):</strong> Pendiente</span>"
            f"<span class='flag-badge'>Esperando retorno a 0</span>"
        )

    flags_placeholder.markdown(
        f"""
        <div class="flags-bar">
            <div class="{ss_class}">{ss_texto}</div>
            <div class="{zero_class}">{zero_texto}</div>
        </div>
        """,
        unsafe_allow_html=True
    )

    # Aviso destacado de FALLA diferenciado por tipo (rojo: perturbación infinita | ámbar: falla de guiado / inestabilidad)
    if en_falla and falla_tipo == "infinita":
        falla_placeholder.markdown(
            f"""
            <div class="falla-banner">
                <span><strong>AVISO DE FALLA — PERTURBACIÓN INFINITA (t = {sim['flag_falla_t']:.2f} s):</strong> {sim['falla_motivo']}</span>
                <span style="white-space:nowrap; margin-left:12px;"><strong>FALLA (t fin → ∞)</strong></span>
            </div>
            """,
            unsafe_allow_html=True
        )
    elif en_falla:
        falla_placeholder.markdown(
            f"""
            <div class="falla-banner-guiado">
                <span><strong>FALLA DE GUIADO / INESTABILIDAD (t = {sim['flag_falla_t']:.2f} s):</strong> {sim['falla_motivo']}</span>
                <span style="white-space:nowrap; margin-left:12px;"><strong>FALLA DE GUIADO</strong></span>
            </div>
            """,
            unsafe_allow_html=True
        )
    else:
        falla_placeholder.empty()


# --- CONFIGURACIÓN BASE DE GRÁFICAS (7 SUBPLOTS INDEPENDIENTES PROPORCIONADOS) ---
fig, axs = plt.subplots(
    7,
    1,
    figsize=(11, alto_fig),
    sharex=True,
    gridspec_kw={"height_ratios": [0.65, 1.90, 1.15, 1.35, 1.05, 1.05, 1.05]},
)

r_lim = 0.15
y_lim = 0.18 if auto_y_pos else 0.36
fb_lim = 0.18 if auto_y_pos else 0.36
e_lim = 0.15
uctrl_lim = 0.50
u_lim = 0.50
p_lim = 0.60

# 1. Valor de Referencia (Posición Deseada = 0 m)
(line_r,) = axs[0].plot([], [], label=r'Referencia $\theta_i[kT] = 0$ [m]', color='#111827', linewidth=1.6)
(dot_r,) = axs[0].plot([], [], 'o', color='#111827', markersize=4.5)
axs[0].set_xlim(0, T_total)
axs[0].set_ylim(-r_lim, r_lim)
axs[0].set_ylabel('Ref. [m]', fontsize=7.8, fontweight='bold')
axs[0].tick_params(labelsize=7.5)
axs[0].grid(True, alpha=0.35, linestyle='--')

# 2. Posición Lateral Real
(line_y,) = axs[1].plot([], [], label=r'Posición real $\theta_o(t)$ [m]', color='#1f77b4', linewidth=2.1)
(dot_y,) = axs[1].plot([], [], 'o', color='#1f77b4', markersize=5.0)
axs[1].axhline(0.0, linestyle='--', color='black', linewidth=0.9, alpha=0.6)
axs[1].axhspan(-banda_muerta, banda_muerta, color='green', alpha=0.15, label=f'Zona de error admisible (±{banda_muerta:.2f} m)')
axs[1].axhline(0.30, color='red', linestyle=':', linewidth=1.1, label='Límite carril (±0.30 m)')
axs[1].axhline(-0.30, color='red', linestyle=':', linewidth=1.1)
axs[1].set_ylim(-y_lim, y_lim)
axs[1].set_ylabel('Posición [m]', fontsize=7.8, fontweight='bold')
axs[1].tick_params(labelsize=7.5)
axs[1].grid(True, alpha=0.35, linestyle='--')

# 3. Señal de Retroalimentación (Medida por Cámara R242)
(line_fb,) = axs[2].plot([], [], label=r'Retroalimentación $[kT]$ [m]', color='#0d9488', linewidth=1.6)
(dot_fb,) = axs[2].plot([], [], 'o', color='#0d9488', markersize=4.5)
axs[2].axhline(0.0, linestyle='--', color='black', linewidth=0.9, alpha=0.6)
axs[2].set_ylim(-fb_lim, fb_lim)
axs[2].set_ylabel('Retroalim. [m]', fontsize=7.8, fontweight='bold')
axs[2].tick_params(labelsize=7.5)
axs[2].grid(True, alpha=0.35, linestyle='--')

# 4. Señal de Error
(line_e,) = axs[3].plot([], [], label=r'Error $e[kT]$ [m]', color='#d62728', linewidth=1.5)
(dot_e,) = axs[3].plot([], [], 'o', color='#d62728', markersize=4.5)
axs[3].axhline(0.0, linestyle='--', color='black', linewidth=0.9, alpha=0.6)
axs[3].set_ylim(-e_lim, e_lim)
axs[3].set_ylabel('Error [m]', fontsize=7.8, fontweight='bold')
axs[3].tick_params(labelsize=7.5)
axs[3].grid(True, alpha=0.35, linestyle='--')

# 5. Señal del Controlador PID (Salida cruda antes de saturación)
(line_uctrl,) = axs[4].plot([], [], label=r'Mando PID $u_{PID}[kT]$ [Nm]', color='#2563eb', linewidth=1.5)
(dot_uctrl,) = axs[4].plot([], [], 'o', color='#2563eb', markersize=4.5)
axs[4].axhline(0.0, linestyle='--', color='black', linewidth=0.9, alpha=0.6)
axs[4].axhline(torque_max, color='#dc2626', linestyle=':', linewidth=1.0, label=f'Saturación EPS (±{torque_max:.1f} Nm)')
axs[4].axhline(-torque_max, color='#dc2626', linestyle=':', linewidth=1.0)
axs[4].set_ylim(-uctrl_lim, uctrl_lim)
axs[4].set_ylabel('Ctrl. PID [Nm]', fontsize=7.8, fontweight='bold')
axs[4].tick_params(labelsize=7.5)
axs[4].grid(True, alpha=0.35, linestyle='--')

# 6. Torque Corrector EPS (Salida del bloque actuador saturado)
(line_u,) = axs[5].plot([], [], label=r'Torque EPS $u(t)$ [Nm]', color='#9467bd', linewidth=1.5)
(dot_u,) = axs[5].plot([], [], 'o', color='#9467bd', markersize=4.5)
axs[5].axhline(0.0, linestyle='--', color='black', linewidth=0.9, alpha=0.6)
axs[5].set_ylim(-u_lim, u_lim)
axs[5].set_ylabel('Torque [Nm]', fontsize=7.8, fontweight='bold')
axs[5].tick_params(labelsize=7.5)
axs[5].grid(True, alpha=0.35, linestyle='--')

# 7. Intensidad de Perturbación Externa
etiqueta_pert = f"Perturbación θd(t): {tipo_pert} (FALLA: t fin → ∞)" if pert_sin_fin else f"Perturbación θd(t): {tipo_pert}"
(line_p,) = axs[6].plot([], [], label=etiqueta_pert, color='#ff7f0e', linewidth=1.5)
(dot_p,) = axs[6].plot([], [], 'o', color='#ff7f0e', markersize=4.5)
axs[6].axhline(0.0, linestyle='--', color='black', linewidth=0.9, alpha=0.6)
axs[6].set_ylim(-p_lim, p_lim)
axs[6].set_ylabel('Perturbación', fontsize=7.8, fontweight='bold')
axs[6].set_xlabel('Tiempo [s]', fontsize=8.5, fontweight='bold')
axs[6].tick_params(labelsize=7.5)
axs[6].grid(True, alpha=0.35, linestyle='--')

# Cursores verticales en los 7 gráficos
vlines = [ax.axvline(0.0, color='#64748b', linestyle='-.', linewidth=0.9, alpha=0.6) for ax in axs]

# Líneas de referencia para Flags (Estado Estable, Error = 0 y Falla) en los 7 gráficos
flag_ss_lines = [ax.axvline(0.0, color='#16a34a', linestyle='--', linewidth=1.1, alpha=0.8, visible=False) for ax in axs]
flag_zero_lines = [ax.axvline(0.0, color='#0284c7', linestyle='--', linewidth=1.1, alpha=0.8, visible=False) for ax in axs]
flag_falla_lines = [ax.axvline(0.0, color='#dc2626', linestyle='-', linewidth=1.5, alpha=0.9, visible=False) for ax in axs]
flag_ss_lines[3].set_label("Flag Estado Estable")
flag_zero_lines[3].set_label("Flag Error = 0")
flag_falla_lines[1].set_label("Falla (Divergencia)")

falla_text_mpl = axs[1].text(
    0.985,
    0.88,
    "",
    transform=axs[1].transAxes,
    ha="right",
    va="top",
    fontsize=8.2,
    fontweight="bold",
    color="#991b1b",
    bbox=dict(boxstyle="round,pad=0.3", facecolor="#fef2f2", edgecolor="#dc2626", linewidth=1.2),
    visible=False,
)

# Referencias visuales para t_inicio y t_fin (si t_fin está definido)
refs_tiempo = [t_inicio] if (t_fin_eff is None) else [t_inicio, t_fin_eff]
for ax in axs:
    ax.axvline(t_inicio, color='#ff7f0e', linestyle=':', linewidth=0.9, alpha=0.55)
    if t_fin_eff is not None:
        ax.axvline(t_fin_eff, color='#ff7f0e', linestyle=':', linewidth=0.9, alpha=0.55)


def actualizar_xticks(x_min: float, x_max: float, paso_forzado: float | None = None):
    span = max(0.1, x_max - x_min)
    if paso_forzado is not None and paso_forzado > 0:
        tick_step = paso_forzado
    elif span <= 1.0:
        tick_step = 0.1
    elif span <= 2.5:
        tick_step = 0.25
    elif span <= 5.0:
        tick_step = 0.5
    elif span <= 10.0:
        tick_step = 1.0
    elif span <= 20.0:
        tick_step = 2.0
    elif span <= 50.0:
        tick_step = 5.0
    else:
        tick_step = 10.0

    inicio_tick = np.ceil(x_min / tick_step) * tick_step
    base_ticks = list(np.arange(inicio_tick, x_max + 1e-9, tick_step))
    min_gap = span * 0.035

    refs_dinamicas = list(refs_tiempo)
    if sim["flag_ss_t"] is not None:
        refs_dinamicas.append(sim["flag_ss_t"])
    if sim["flag_zero_t"] is not None:
        refs_dinamicas.append(sim["flag_zero_t"])
    if sim["flag_falla_t"] is not None:
        refs_dinamicas.append(sim["flag_falla_t"])

    valid_refs = [float(rv) for rv in refs_dinamicas if x_min <= rv <= x_max]
    x_ticks = [bt for bt in base_ticks if all(abs(bt - rv) >= min_gap for rv in valid_refs)]
    for rv in valid_refs:
        if all(abs(rv - tv) >= min_gap * 0.6 for tv in x_ticks):
            x_ticks.append(rv)
    x_ticks.sort()
    axs[6].set_xticks(x_ticks)
    axs[6].set_xticklabels([f"{tv:.2f}".rstrip('0').rstrip('.') for tv in x_ticks])


actualizar_xticks(0.0, T_total)

# Mostrar números del eje X (tiempo) en los 7 gráficos
for ax in axs:
    ax.tick_params(axis='x', labelbottom=True, labelsize=7.3)

# Configuración de referencias (leyendas) para no tapar los datos
if pos_leyenda == "Exterior derecha (no tapa gráficos)":
    for ax in axs:
        ax.legend(loc='center left', bbox_to_anchor=(1.01, 0.5), fontsize=6.8, frameon=True, facecolor='#fafafa', edgecolor='#dddddd')
    plt.subplots_adjust(left=0.09, right=0.73, top=0.97, bottom=0.06, hspace=0.40)
elif pos_leyenda == "Superior":
    for ax in axs:
        ax.legend(loc='lower left', bbox_to_anchor=(0.0, 1.02), ncol=3, fontsize=6.5, frameon=False)
    plt.subplots_adjust(left=0.09, right=0.98, top=0.94, bottom=0.06, hspace=0.58)
else:
    plt.subplots_adjust(left=0.09, right=0.98, top=0.97, bottom=0.06, hspace=0.40)


def render_frame(
    x_min: float,
    x_max: float,
    mostrar_cursor: bool,
    es_final_finito: bool = False,
    paso_xticks: float | None = None
):
    global y_lim, fb_lim, e_lim, uctrl_lim, u_lim, p_lim

    n_hist = len(sim["t"])
    if n_hist == 0:
        return

    i_ini = max(0, int(np.floor(x_min / dt)) - 1)
    i_fin = min(n_hist, int(np.ceil(x_max / dt)) + 2)

    t_arr = sim["t"][i_ini:i_fin]
    r_arr = sim["r"][i_ini:i_fin]
    y_arr = sim["y"][i_ini:i_fin]
    fb_arr = sim["y_fb"][i_ini:i_fin]
    e_arr = sim["e"][i_ini:i_fin]
    uctrl_arr = sim["u_ctrl"][i_ini:i_fin]
    u_arr = sim["u"][i_ini:i_fin]
    p_arr = sim["p"][i_ini:i_fin]

    line_r.set_data(t_arr, r_arr)
    line_y.set_data(t_arr, y_arr)
    line_fb.set_data(t_arr, fb_arr)
    line_e.set_data(t_arr, e_arr)
    line_uctrl.set_data(t_arr, uctrl_arr)
    line_u.set_data(t_arr, u_arr)
    line_p.set_data(t_arr, p_arr)

    axs[0].set_xlim(x_min, x_max)
    actualizar_xticks(x_min, x_max, paso_forzado=paso_xticks)

    # Mostrar líneas verticales de flags si ya ocurrieron
    if sim["flag_ss_t"] is not None:
        for ln in flag_ss_lines:
            ln.set_xdata([sim["flag_ss_t"], sim["flag_ss_t"]])
            ln.set_visible(x_min <= sim["flag_ss_t"] <= x_max)
    if sim["flag_zero_t"] is not None:
        for ln in flag_zero_lines:
            ln.set_xdata([sim["flag_zero_t"], sim["flag_zero_t"]])
            ln.set_visible(x_min <= sim["flag_zero_t"] <= x_max)
    if sim["flag_falla_t"] is not None:
        es_guiado = (sim.get("falla_tipo") == "guiado")
        color_linea_f = "#d97706" if es_guiado else "#dc2626"
        color_texto_f = "#92400e" if es_guiado else "#991b1b"
        color_fondo_f = "#fffbeb" if es_guiado else "#fef2f2"
        txt_box_f = (
            f"FALLA DE GUIADO / INESTABILIDAD (t = {sim['flag_falla_t']:.2f} s)"
            if es_guiado
            else f"FALLA: PERTURBACIÓN ∞ (t = {sim['flag_falla_t']:.2f} s)"
        )
        for ln in flag_falla_lines:
            ln.set_color(color_linea_f)
            ln.set_xdata([sim["flag_falla_t"], sim["flag_falla_t"]])
            ln.set_visible(x_min <= sim["flag_falla_t"] <= x_max)
        falla_text_mpl.set_text(txt_box_f)
        falla_text_mpl.set_color(color_texto_f)
        falla_text_mpl.set_bbox(
            dict(boxstyle="round,pad=0.3", facecolor=color_fondo_f, edgecolor=color_linea_f, linewidth=1.2)
        )
        falla_text_mpl.set_visible(True)
    else:
        falla_text_mpl.set_visible(False)

    # Ajustar dinámicamente los límites verticales a la ventana visible para ver bien el detalle
    if y_arr:
        peak_y = max(abs(v) for v in y_arr)
        peak_fb = max(abs(v) for v in fb_arr)
        peak_e = max(abs(v) for v in e_arr)
        peak_uctrl = max(abs(v) for v in uctrl_arr)
        peak_u = max(abs(v) for v in u_arr)
        peak_p = max(abs(v) for v in p_arr)

        if auto_y_pos:
            y_min_floor = 0.36 if peak_y >= 0.24 else 0.04
            fb_min_floor = 0.36 if peak_fb >= 0.24 else 0.04
            y_lim = max(y_min_floor, peak_y * 1.25)
            fb_lim = max(fb_min_floor, peak_fb * 1.25)
            e_lim = max(0.03, peak_e * 1.25)
            uctrl_lim = max(0.20, peak_uctrl * 1.25)
            u_lim = max(0.20, peak_u * 1.25)
            p_lim = max(0.25, peak_p * 1.25)
            axs[1].set_ylim(-y_lim, y_lim)
            axs[2].set_ylim(-fb_lim, fb_lim)
            axs[3].set_ylim(-e_lim, e_lim)
            axs[4].set_ylim(-uctrl_lim, uctrl_lim)
            axs[5].set_ylim(-u_lim, u_lim)
            axs[6].set_ylim(-p_lim, p_lim)
        else:
            y_req = max(0.36, peak_y * 1.15)
            fb_req = max(0.36, peak_fb * 1.15)
            e_req = max(0.15, peak_e * 1.15)
            uctrl_req = max(0.60, peak_uctrl * 1.15)
            u_req = max(0.60, peak_u * 1.15)
            p_req = max(0.60, peak_p * 1.15)

            if y_req > y_lim:
                y_lim = y_req
                axs[1].set_ylim(-y_lim, y_lim)
            if fb_req > fb_lim:
                fb_lim = fb_req
                axs[2].set_ylim(-fb_lim, fb_lim)
            if e_req > e_lim:
                e_lim = e_req
                axs[3].set_ylim(-e_lim, e_lim)
            if uctrl_req > uctrl_lim:
                uctrl_lim = uctrl_req
                axs[4].set_ylim(-uctrl_lim, uctrl_lim)
            if u_req > u_lim:
                u_lim = u_req
                axs[5].set_ylim(-u_lim, u_lim)
            if p_req > p_lim:
                p_lim = p_req
                axs[6].set_ylim(-p_lim, p_lim)

    if mostrar_cursor and t_arr:
        t_cur = sim["t"][-1]
        dot_r.set_data([t_cur], [sim["r"][-1]])
        dot_y.set_data([t_cur], [sim["y"][-1]])
        dot_fb.set_data([t_cur], [sim["y_fb"][-1]])
        dot_e.set_data([t_cur], [sim["e"][-1]])
        dot_uctrl.set_data([t_cur], [sim["u_ctrl"][-1]])
        dot_u.set_data([t_cur], [sim["u"][-1]])
        dot_p.set_data([t_cur], [sim["p"][-1]])
        for vl in vlines:
            vl.set_xdata([t_cur, t_cur])
            vl.set_visible(True)
    else:
        dot_r.set_data([], [])
        dot_y.set_data([], [])
        dot_fb.set_data([], [])
        dot_e.set_data([], [])
        dot_uctrl.set_data([], [])
        dot_u.set_data([], [])
        dot_p.set_data([], [])
        for vl in vlines:
            vl.set_visible(False)

    render_metrics_and_flags(idx_fin=n_hist, es_final_finito=es_final_finito)
    try:
        plot_placeholder.pyplot(fig, width="stretch")
    except TypeError:
        plot_placeholder.pyplot(fig, use_container_width=True)


def render_plotly_interactivo(x_min: float, x_max: float, es_final_finito: bool = False):
    if not PLOTLY_DISPONIBLE:
        render_frame(x_min, x_max, mostrar_cursor=False, es_final_finito=es_final_finito)
        return

    n_hist = len(sim["t"])
    if n_hist == 0:
        return

    t_all = sim["t"]
    r_all = sim["r"]
    y_all = sim["y"]
    fb_all = sim["y_fb"]
    e_all = sim["e"]
    uctrl_all = sim["u_ctrl"]
    u_all = sim["u"]
    p_all = sim["p"]

    altura_px = 960 if tamano_graf == "Ajustar a pantalla (Compacta)" else (1180 if tamano_graf == "Mediana" else 1460)

    fig_p = make_subplots(
        rows=7,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.052,
        row_heights=[0.08, 0.24, 0.14, 0.16, 0.13, 0.13, 0.12]
    )

    # 1. Valor de Referencia
    fig_p.add_trace(
        go.Scatter(x=t_all, y=r_all, name="Referencia θi[kT] = 0 [m]", line=dict(color="#111827", width=1.8)),
        row=1, col=1
    )

    # 2. Posición Lateral Real
    fig_p.add_hrect(
        y0=-banda_muerta, y1=banda_muerta,
        fillcolor="rgba(34, 197, 94, 0.14)", line_width=0, row=2, col=1
    )
    fig_p.add_hline(y=0.0, line_dash="dash", line_color="black", line_width=1, row=2, col=1)
    fig_p.add_hline(y=0.30, line_dash="dot", line_color="red", line_width=1.2, row=2, col=1)
    fig_p.add_hline(y=-0.30, line_dash="dot", line_color="red", line_width=1.2, row=2, col=1)
    fig_p.add_trace(
        go.Scatter(x=t_all, y=y_all, name="Posición real θo(t) [m]", line=dict(color="#1f77b4", width=2)),
        row=2, col=1
    )

    # 3. Señal de Retroalimentación
    fig_p.add_trace(
        go.Scatter(x=t_all, y=fb_all, name="Retroalimentación [kT] [m]", line=dict(color="#0d9488", width=1.8)),
        row=3, col=1
    )

    # 4. Señal de Error
    fig_p.add_trace(
        go.Scatter(x=t_all, y=e_all, name="Error e[kT] [m]", line=dict(color="#d62728", width=1.8)),
        row=4, col=1
    )

    # 5. Señal del Controlador PID (antes de saturación)
    fig_p.add_hline(y=torque_max, line_dash="dot", line_color="#dc2626", line_width=1.1, row=5, col=1)
    fig_p.add_hline(y=-torque_max, line_dash="dot", line_color="#dc2626", line_width=1.1, row=5, col=1)
    fig_p.add_trace(
        go.Scatter(x=t_all, y=uctrl_all, name="Mando PID u_PID[kT] [Nm]", line=dict(color="#2563eb", width=1.8)),
        row=5, col=1
    )

    # 6. Torque Corrector EPS (saturado)
    fig_p.add_trace(
        go.Scatter(x=t_all, y=u_all, name="Torque EPS u(t) [Nm]", line=dict(color="#9467bd", width=1.8)),
        row=6, col=1
    )

    # 7. Perturbación Externa
    fig_p.add_trace(
        go.Scatter(x=t_all, y=p_all, name=etiqueta_pert, line=dict(color="#ff7f0e", width=1.8)),
        row=7, col=1
    )

    es_guiado_p = (sim.get("falla_tipo") == "guiado")
    color_falla_p = "#d97706" if es_guiado_p else "#dc2626"

    # Líneas verticales de referencia (t_inicio, t_fin, flags y falla)
    for row_idx in range(1, 8):
        fig_p.add_vline(x=t_inicio, line_dash="dot", line_color="rgba(255,127,14,0.65)", line_width=1, row=row_idx, col=1)
        if t_fin_eff is not None:
            fig_p.add_vline(x=t_fin_eff, line_dash="dot", line_color="rgba(255,127,14,0.65)", line_width=1, row=row_idx, col=1)
        if sim["flag_ss_t"] is not None:
            fig_p.add_vline(x=sim["flag_ss_t"], line_dash="dash", line_color="#16a34a", line_width=1.3, row=row_idx, col=1)
        if sim["flag_zero_t"] is not None:
            fig_p.add_vline(x=sim["flag_zero_t"], line_dash="dash", line_color="#0284c7", line_width=1.3, row=row_idx, col=1)
        if sim["flag_falla_t"] is not None:
            fig_p.add_vline(x=sim["flag_falla_t"], line_dash="solid", line_color=color_falla_p, line_width=1.6, row=row_idx, col=1)

    if sim["flag_falla_t"] is not None:
        txt_p = (
            f"<b>FALLA DE GUIADO / INESTABILIDAD (t = {sim['flag_falla_t']:.2f} s)</b>"
            if es_guiado_p
            else f"<b>FALLA: PERTURBACIÓN ∞ (t = {sim['flag_falla_t']:.2f} s)</b>"
        )
        fig_p.add_annotation(
            x=0.99,
            y=0.92,
            xref="x2 domain",
            yref="y2 domain",
            text=txt_p,
            showarrow=False,
            xanchor="right",
            yanchor="top",
            bgcolor="#fffbeb" if es_guiado_p else "#fef2f2",
            bordercolor=color_falla_p,
            borderwidth=1.5,
            borderpad=4,
            font=dict(color="#92400e" if es_guiado_p else "#991b1b", size=11),
        )

    estilo_eje = dict(
        gridcolor="#cbd5e1",
        griddash="dot",
        showline=True,
        linecolor="#64748b",
        linewidth=1,
        mirror=True,
        tickfont=dict(color="#000000", size=10.5),
        title_font=dict(color="#000000", size=11),
        zerolinecolor="#94a3b8",
    )

    i_ini_p = max(0, int(np.floor(x_min / dt)) - 1)
    i_fin_p = min(n_hist, int(np.ceil(x_max / dt)) + 2)

    def calc_rango_y(arr_all: list[float], piso: float, minimo_carril: bool = False) -> float:
        seg = arr_all[i_ini_p:i_fin_p] or arr_all
        pico = max((abs(v) for v in seg), default=piso)
        if minimo_carril and not auto_y_pos:
            return max(0.36, pico * 1.15)
        if minimo_carril and pico >= 0.24:
            return max(0.36, pico * 1.25)
        return max(piso, pico * 1.25)

    y_range_p = calc_rango_y(y_all, 0.04, minimo_carril=True)
    fb_range_p = calc_rango_y(fb_all, 0.04, minimo_carril=True)
    e_range_p = calc_rango_y(e_all, 0.03)
    uctrl_range_p = calc_rango_y(uctrl_all, 0.20)
    u_range_p = calc_rango_y(u_all, 0.20)
    p_range_p = calc_rango_y(p_all, 0.25)

    # fixedrange=True en eje Y: al usar la rueda del mouse o arrastrar, solo se hace zoom/desplazamiento
    # en el eje del tiempo (X), manteniendo los 7 ejes Y siempre proporcionados y centrados.
    fig_p.update_yaxes(title_text="Ref. [m]", range=[-0.15, 0.15], fixedrange=True, row=1, col=1, **estilo_eje)
    fig_p.update_yaxes(title_text="Posición [m]", range=[-y_range_p, y_range_p], fixedrange=True, row=2, col=1, **estilo_eje)
    fig_p.update_yaxes(title_text="Retroalim. [m]", range=[-fb_range_p, fb_range_p], fixedrange=True, row=3, col=1, **estilo_eje)
    fig_p.update_yaxes(title_text="Error [m]", range=[-e_range_p, e_range_p], fixedrange=True, row=4, col=1, **estilo_eje)
    fig_p.update_yaxes(title_text="Ctrl. PID [Nm]", range=[-uctrl_range_p, uctrl_range_p], fixedrange=True, row=5, col=1, **estilo_eje)
    fig_p.update_yaxes(title_text="Torque [Nm]", range=[-u_range_p, u_range_p], fixedrange=True, row=6, col=1, **estilo_eje)
    fig_p.update_yaxes(title_text="Perturbación", range=[-p_range_p, p_range_p], fixedrange=True, row=7, col=1, **estilo_eje)

    for row_idx in range(1, 7):
        fig_p.update_xaxes(range=[max(0.0, x_min), x_max], minallowed=0.0, showticklabels=True, row=row_idx, col=1, **estilo_eje)
    fig_p.update_xaxes(title_text="Tiempo [s]", range=[max(0.0, x_min), x_max], minallowed=0.0, showticklabels=True, row=7, col=1, **estilo_eje)

    mostrar_leyenda = (pos_leyenda != "Ocultar")
    leyenda_cfg = (
        dict(
            orientation="h",
            yanchor="bottom",
            y=1.02,
            xanchor="left",
            x=0.0,
            bgcolor="#ffffff",
            bordercolor="#cbd5e1",
            borderwidth=1,
            font=dict(color="#000000", size=10.5),
        )
        if pos_leyenda == "Superior"
        else dict(
            orientation="v",
            yanchor="middle",
            y=0.5,
            xanchor="left",
            x=1.015,
            bgcolor="#fafafa",
            bordercolor="#cbd5e1",
            borderwidth=1,
            font=dict(color="#000000", size=10.5),
        )
    )

    fig_p.update_layout(
        template="plotly_white",
        height=altura_px,
        margin=dict(l=80, r=20 if pos_leyenda != "Exterior derecha (no tapa gráficos)" else 230, t=35, b=45),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#000000", size=11),
        dragmode="pan",
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#64748b", font=dict(color="#000000", size=11)),
        showlegend=mostrar_leyenda,
        legend=leyenda_cfg,
    )

    render_metrics_and_flags(idx_fin=n_hist, es_final_finito=es_final_finito)
    plot_placeholder.plotly_chart(
        fig_p,
        theme=None,
        use_container_width=True,
        config={"scrollZoom": True, "displaylogo": False}
    )


OPCIONES_SENALES = [
    "Referencia",
    "Posición",
    "Retroalimentación",
    "Error",
    "Ctrl. PID",
    "Torque",
    "Perturbación",
]

OPCIONES_DETALLE_GRAF = ["Todos (7)"] + OPCIONES_SENALES


def obtener_mapa_senales() -> dict:
    return {
        "Referencia": (sim["r"], "Referencia θi[kT] = 0 [m]", "Ref. [m]", "#111827", 0.15),
        "Posición": (sim["y"], "Posición real θo(t) [m]", "Posición [m]", "#1f77b4", 0.02),
        "Retroalimentación": (sim["y_fb"], "Retroalimentación [kT] [m]", "Retroalim. [m]", "#0d9488", 0.02),
        "Error": (sim["e"], "Error e[kT] [m]", "Error [m]", "#d62728", 0.02),
        "Ctrl. PID": (sim["u_ctrl"], "Mando PID u_PID[kT] [Nm]", "Ctrl. PID [Nm]", "#2563eb", 0.15),
        "Torque": (sim["u"], "Torque EPS u(t) [Nm]", "Torque [Nm]", "#9467bd", 0.15),
        "Perturbación": (sim["p"], etiqueta_pert, "Perturbación", "#ff7f0e", 0.20),
    }


def _agregar_senal_a_plotly(
    fig_obj,
    seleccion: str,
    x_min: float,
    x_max: float,
    row_idx: int | None = None,
):
    n_hist = len(sim["t"])
    t_all = sim["t"]
    datos, nombre_traza, titulo_y, color_traza, piso_y = obtener_mapa_senales()[seleccion]

    i_ini_p = max(0, int(np.floor(x_min / dt)) - 1)
    i_fin_p = min(n_hist, int(np.ceil(x_max / dt)) + 2)
    seg = datos[i_ini_p:i_fin_p] or datos
    y_min_seg = min(seg)
    y_max_seg = max(seg)
    amplitud = max(y_max_seg - y_min_seg, piso_y)
    margen = amplitud * 0.18
    rango_y = [y_min_seg - margen, y_max_seg + margen]

    kw_row = {"row": row_idx, "col": 1} if row_idx is not None else {}

    if seleccion == "Posición":
        fig_obj.add_hrect(
            y0=-banda_muerta,
            y1=banda_muerta,
            fillcolor="rgba(34, 197, 94, 0.14)",
            line_width=0,
            **kw_row,
        )
        fig_obj.add_hline(y=0.0, line_dash="dash", line_color="black", line_width=1, **kw_row)
        fig_obj.add_hline(y=0.30, line_dash="dot", line_color="red", line_width=1.2, **kw_row)
        fig_obj.add_hline(y=-0.30, line_dash="dot", line_color="red", line_width=1.2, **kw_row)
    elif seleccion == "Ctrl. PID":
        fig_obj.add_hline(y=0.0, line_dash="dash", line_color="black", line_width=1, **kw_row)
        fig_obj.add_hline(y=torque_max, line_dash="dot", line_color="#dc2626", line_width=1.1, **kw_row)
        fig_obj.add_hline(y=-torque_max, line_dash="dot", line_color="#dc2626", line_width=1.1, **kw_row)
    else:
        fig_obj.add_hline(y=0.0, line_dash="dash", line_color="black", line_width=1, **kw_row)

    fig_obj.add_trace(
        go.Scatter(
            x=t_all,
            y=datos,
            name=nombre_traza,
            line=dict(color=color_traza, width=2.4),
            hovertemplate="t = %{x:.2f} s<br>" + titulo_y + " = %{y:.5f}<extra></extra>",
        ),
        **kw_row,
    )

    es_guiado_p = (sim.get("falla_tipo") == "guiado")
    color_falla_p = "#d97706" if es_guiado_p else "#dc2626"

    fig_obj.add_vline(x=t_inicio, line_dash="dot", line_color="rgba(255,127,14,0.75)", line_width=1.2, **kw_row)
    if t_fin_eff is not None:
        fig_obj.add_vline(x=t_fin_eff, line_dash="dot", line_color="rgba(255,127,14,0.75)", line_width=1.2, **kw_row)
    if sim["flag_ss_t"] is not None:
        fig_obj.add_vline(x=sim["flag_ss_t"], line_dash="dash", line_color="#16a34a", line_width=1.4, **kw_row)
    if sim["flag_zero_t"] is not None:
        fig_obj.add_vline(x=sim["flag_zero_t"], line_dash="dash", line_color="#0284c7", line_width=1.4, **kw_row)
    if sim["flag_falla_t"] is not None:
        fig_obj.add_vline(x=sim["flag_falla_t"], line_dash="solid", line_color=color_falla_p, line_width=1.8, **kw_row)

    return nombre_traza, titulo_y, rango_y


def render_plotly_individual(seleccion: str, x_min: float, x_max: float, es_final_finito: bool = False):
    if not PLOTLY_DISPONIBLE:
        render_frame(x_min, x_max, mostrar_cursor=False, es_final_finito=es_final_finito)
        return

    n_hist = len(sim["t"])
    if n_hist == 0:
        return

    fig_ind = go.Figure()
    nombre_traza, titulo_y, rango_y = _agregar_senal_a_plotly(fig_ind, seleccion, x_min, x_max, row_idx=None)

    if sim["flag_falla_t"] is not None:
        es_guiado_p = (sim.get("falla_tipo") == "guiado")
        color_falla_p = "#d97706" if es_guiado_p else "#dc2626"
        txt_p = (
            f"<b>FALLA DE GUIADO / INESTABILIDAD (t = {sim['flag_falla_t']:.2f} s)</b>"
            if es_guiado_p
            else f"<b>FALLA: PERTURBACIÓN ∞ (t = {sim['flag_falla_t']:.2f} s)</b>"
        )
        fig_ind.add_annotation(
            x=0.99,
            y=0.96,
            xref="paper",
            yref="paper",
            text=txt_p,
            showarrow=False,
            xanchor="right",
            yanchor="top",
            bgcolor="#fffbeb" if es_guiado_p else "#fef2f2",
            bordercolor=color_falla_p,
            borderwidth=1.5,
            borderpad=4,
            font=dict(color="#92400e" if es_guiado_p else "#991b1b", size=11.5),
        )

    estilo_eje = dict(
        gridcolor="#cbd5e1",
        griddash="dot",
        showline=True,
        linecolor="#64748b",
        linewidth=1,
        mirror=True,
        tickfont=dict(color="#000000", size=11),
        title_font=dict(color="#000000", size=12),
        zerolinecolor="#94a3b8",
    )

    # En vista individual: zoom libre en ambos ejes (X e Y) con la rueda del mouse para inspeccionar en máximo detalle
    fig_ind.update_xaxes(
        title_text="Tiempo [s]",
        range=[max(0.0, x_min), x_max],
        minallowed=0.0,
        **estilo_eje,
    )
    fig_ind.update_yaxes(
        title_text=titulo_y,
        range=rango_y,
        fixedrange=False,
        **estilo_eje,
    )

    fig_ind.update_layout(
        template="plotly_white",
        title=dict(
            text=f"Vista ampliada en detalle: {nombre_traza} (zoom libre X e Y con rueda del mouse; doble clic restablece)",
            font=dict(color="#0f172a", size=13),
            x=0.01,
        ),
        height=520,
        margin=dict(l=75, r=25, t=48, b=48),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#000000", size=11),
        dragmode="pan",
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#64748b", font=dict(color="#000000", size=11.5)),
        showlegend=False,
    )

    render_metrics_and_flags(idx_fin=n_hist, es_final_finito=es_final_finito)
    plot_placeholder.plotly_chart(
        fig_ind,
        theme=None,
        use_container_width=True,
        config={"scrollZoom": True, "displaylogo": False},
    )


def render_plotly_comparar(sel_sup: str, sel_inf: str, x_min: float, x_max: float, es_final_finito: bool = False):
    if not PLOTLY_DISPONIBLE:
        render_frame(x_min, x_max, mostrar_cursor=False, es_final_finito=es_final_finito)
        return

    n_hist = len(sim["t"])
    if n_hist == 0:
        return

    mapa = obtener_mapa_senales()
    titulo_sup = mapa[sel_sup][1]
    titulo_inf = mapa[sel_inf][1]

    fig_cmp = make_subplots(
        rows=2,
        cols=1,
        shared_xaxes=True,
        vertical_spacing=0.11,
        subplot_titles=(titulo_sup, titulo_inf),
    )

    _, titulo_y_sup, rango_y_sup = _agregar_senal_a_plotly(fig_cmp, sel_sup, x_min, x_max, row_idx=1)
    _, titulo_y_inf, rango_y_inf = _agregar_senal_a_plotly(fig_cmp, sel_inf, x_min, x_max, row_idx=2)

    if sim["flag_falla_t"] is not None:
        es_guiado_p = (sim.get("falla_tipo") == "guiado")
        color_falla_p = "#d97706" if es_guiado_p else "#dc2626"
        txt_p = (
            f"<b>FALLA DE GUIADO / INESTABILIDAD (t = {sim['flag_falla_t']:.2f} s)</b>"
            if es_guiado_p
            else f"<b>FALLA: PERTURBACIÓN ∞ (t = {sim['flag_falla_t']:.2f} s)</b>"
        )
        fig_cmp.add_annotation(
            x=0.99,
            y=0.97,
            xref="x domain",
            yref="y domain",
            text=txt_p,
            showarrow=False,
            xanchor="right",
            yanchor="top",
            bgcolor="#fffbeb" if es_guiado_p else "#fef2f2",
            bordercolor=color_falla_p,
            borderwidth=1.5,
            borderpad=4,
            font=dict(color="#92400e" if es_guiado_p else "#991b1b", size=11),
        )

    estilo_eje = dict(
        gridcolor="#cbd5e1",
        griddash="dot",
        showline=True,
        linecolor="#64748b",
        linewidth=1,
        mirror=True,
        tickfont=dict(color="#000000", size=11),
        title_font=dict(color="#000000", size=12),
        zerolinecolor="#94a3b8",
    )

    fig_cmp.update_xaxes(range=[max(0.0, x_min), x_max], minallowed=0.0, showticklabels=True, row=1, col=1, **estilo_eje)
    fig_cmp.update_xaxes(title_text="Tiempo [s]", range=[max(0.0, x_min), x_max], minallowed=0.0, showticklabels=True, row=2, col=1, **estilo_eje)
    fig_cmp.update_yaxes(title_text=titulo_y_sup, range=rango_y_sup, fixedrange=False, row=1, col=1, **estilo_eje)
    fig_cmp.update_yaxes(title_text=titulo_y_inf, range=rango_y_inf, fixedrange=False, row=2, col=1, **estilo_eje)

    for ann in fig_cmp.layout.annotations:
        if ann.text in (titulo_sup, titulo_inf):
            ann.font = dict(color="#0f172a", size=12.5)

    fig_cmp.update_layout(
        template="plotly_white",
        height=680,
        margin=dict(l=75, r=25, t=42, b=48),
        plot_bgcolor="#ffffff",
        paper_bgcolor="#ffffff",
        font=dict(color="#000000", size=11),
        dragmode="pan",
        hovermode="x unified",
        hoverlabel=dict(bgcolor="#ffffff", bordercolor="#64748b", font=dict(color="#000000", size=11.5)),
        showlegend=False,
    )

    render_metrics_and_flags(idx_fin=n_hist, es_final_finito=es_final_finito)
    plot_placeholder.plotly_chart(
        fig_cmp,
        theme=None,
        use_container_width=True,
        config={"scrollZoom": True, "displaylogo": False},
    )


# --- EJECUCIÓN DE LA SIMULACIÓN O NAVEGACIÓN EN PAUSA ---
config_vel = {
    "Muy lenta": (20, 0.18),
    "Lenta": (25, 0.10),
    "Normal": (35, 0.04),
    "Rápida": (50, 0.01),
}
paso_muestras, pausa_seg = config_vel[velocidad_anim]

if simulacion_infinita:
    if st.session_state["sim_running"]:
        selector_placeholder.empty()
        st.sidebar.success("Simulando en tiempo real — presione **Frenar** para pausar y recorrer el historial.")
        while len(sim["t"]) < MAX_SAMPLES and not sim.get("falla_desborde", False):
            for _ in range(paso_muestras):
                avanzar_paso()
            t_cur = sim["t"][-1]
            x_min = max(0.0, t_cur - T_total)
            x_max = max(T_total, t_cur)
            render_frame(x_min, x_max, mostrar_cursor=True)
            time.sleep(pausa_seg)
        if sim.get("falla_desborde", False):
            st.session_state["sim_running"] = False
            st.rerun()
    else:
        st.sidebar.info("Simulación detenida — seleccione un gráfico arriba para ampliarlo en detalle o use los controles inferiores.")
        if not sim["t"]:
            avanzar_paso()
        t_max = sim["t"][-1]

        if "grafico_detalle_sel" not in st.session_state or st.session_state["grafico_detalle_sel"] not in OPCIONES_DETALLE_GRAF:
            st.session_state["grafico_detalle_sel"] = "Todos (7)"
        if "modo_comparar_2" not in st.session_state:
            st.session_state["modo_comparar_2"] = False

        def on_change_sel_graf():
            st.session_state["modo_comparar_2"] = False

        def on_click_toggle_comparar():
            st.session_state["modo_comparar_2"] = not st.session_state["modo_comparar_2"]

        with selector_placeholder.container():
            col_sel_izq, col_sel_der = st.columns([5.2, 1.3])
            with col_sel_izq:
                if hasattr(st, "segmented_control"):
                    sel_graf = st.segmented_control(
                        "Ampliar gráfico individual en detalle (zoom libre X e Y):",
                        options=OPCIONES_DETALLE_GRAF,
                        key="grafico_detalle_sel",
                        on_change=on_change_sel_graf,
                    )
                    if sel_graf is None:
                        sel_graf = "Todos (7)"
                else:
                    sel_graf = st.radio(
                        "Ampliar gráfico individual en detalle:",
                        options=OPCIONES_DETALLE_GRAF,
                        horizontal=True,
                        key="grafico_detalle_sel",
                        on_change=on_change_sel_graf,
                    )
            with col_sel_der:
                st.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
                en_comparar = bool(st.session_state["modo_comparar_2"])
                st.button(
                    "Salir de comparar" if en_comparar else "Comparar 2 gráficos",
                    type="primary" if en_comparar else "secondary",
                    on_click=on_click_toggle_comparar,
                    use_container_width=True,
                )

            sel_comp_sup = "Referencia"
            sel_comp_inf = "Posición"
            if st.session_state["modo_comparar_2"]:
                if "comp_graf_sup" not in st.session_state:
                    st.session_state["comp_graf_sup"] = "Referencia"
                if "comp_graf_inf" not in st.session_state:
                    st.session_state["comp_graf_inf"] = "Posición"
                col_c1, col_c2 = st.columns(2)
                sel_comp_sup = col_c1.selectbox(
                    "Gráfico superior:",
                    options=OPCIONES_SENALES,
                    key="comp_graf_sup",
                )
                sel_comp_inf = col_c2.selectbox(
                    "Gráfico inferior:",
                    options=OPCIONES_SENALES,
                    key="comp_graf_inf",
                )

        # Controles de navegación temporal debajo del gráfico (con zoom por rueda del mouse en el gráfico)
        max_inicio = max(0.0, round(t_max - T_total, 2))

        def ir_a_instante(t_objetivo: float):
            inicio_obj = float(np.clip(t_objetivo - (T_total / 2.0), 0.0, max_inicio))
            st.session_state["ventana_inicio_slider"] = round(inicio_obj, 2)
            st.session_state["ver_todo_chk"] = False

        def on_change_ir_instante():
            ir_a_instante(float(st.session_state["ir_instante_input"]))

        def on_click_ir_ss():
            if sim["flag_ss_t"] is not None:
                st.session_state["ir_instante_input"] = round(float(sim["flag_ss_t"]), 2)
                ir_a_instante(float(sim["flag_ss_t"]))

        if "ver_todo_chk" not in st.session_state:
            st.session_state["ver_todo_chk"] = False
        col_nav1, col_nav2, col_nav3, col_nav4 = st.columns([3.2, 1.3, 1.3, 1.2])
        ver_todo = col_nav4.checkbox("Ver todo", key="ver_todo_chk")

        if "ir_instante_input" not in st.session_state:
            st.session_state["ir_instante_input"] = round(
                float(sim["flag_ss_t"]) if sim["flag_ss_t"] is not None else t_max, 2
            )
        else:
            st.session_state["ir_instante_input"] = float(
                np.clip(st.session_state["ir_instante_input"], 0.0, max(0.01, round(t_max, 2)))
            )

        col_nav2.number_input(
            "Ir a instante [s]",
            min_value=0.0,
            max_value=max(0.01, round(t_max, 2)),
            step=0.1,
            format="%.2f",
            key="ir_instante_input",
            on_change=on_change_ir_instante,
            disabled=(t_max <= T_total)
        )

        etiqueta_btn_ss = (
            f"Ir a e_ss ({sim['flag_ss_t']:.2f} s)"
            if sim["flag_ss_t"] is not None
            else "e_ss pendiente"
        )
        col_nav3.markdown("<div style='height: 26px;'></div>", unsafe_allow_html=True)
        col_nav3.button(
            etiqueta_btn_ss,
            on_click=on_click_ir_ss,
            disabled=(sim["flag_ss_t"] is None or t_max <= T_total),
            use_container_width=True
        )

        if ver_todo or t_max <= T_total:
            x_min_vista = 0.0
            x_max_vista = max(T_total, t_max)
            info_ss = (
                f" | Estado Estable en t = {sim['flag_ss_t']:.2f} s"
                if sim["flag_ss_t"] is not None
                else ""
            )
            col_nav1.caption(
                f"Historial conservado: 0.00 s a {t_max:.2f} s{info_ss}. "
                f"Use la rueda del mouse sobre el gráfico para hacer zoom y arrastre para desplazarse (doble clic restablece)."
            )
        else:
            if "ventana_inicio_slider" not in st.session_state:
                st.session_state["ventana_inicio_slider"] = max_inicio
            else:
                st.session_state["ventana_inicio_slider"] = float(
                    np.clip(st.session_state["ventana_inicio_slider"], 0.0, max_inicio)
                )
            label_slider = (
                f"Mover ventana del gráfico [s] — Estado Estable en t = {sim['flag_ss_t']:.2f} s"
                if sim["flag_ss_t"] is not None
                else "Mover ventana del gráfico en el tiempo [s]"
            )
            x_min_vista = col_nav1.slider(
                label_slider,
                min_value=0.0,
                max_value=max_inicio,
                step=0.1,
                key="ventana_inicio_slider"
            )
            x_max_vista = x_min_vista + T_total

        if st.session_state["modo_comparar_2"]:
            render_plotly_comparar(sel_comp_sup, sel_comp_inf, x_min_vista, x_max_vista)
        elif sel_graf == "Todos (7)":
            render_plotly_interactivo(x_min_vista, x_max_vista)
        else:
            render_plotly_individual(sel_graf, x_min_vista, x_max_vista)
else:
    n_total = int(round(T_total / dt))
    if len(sim["t"]) < n_total and (st.session_state["sim_running"] or not animar_evolucion):
        if animar_evolucion:
            while len(sim["t"]) < n_total:
                pasos_este_cuadro = min(paso_muestras, n_total - len(sim["t"]))
                for _ in range(pasos_este_cuadro):
                    avanzar_paso()
                es_final = (len(sim["t"]) >= n_total)
                render_frame(0.0, T_total, mostrar_cursor=not es_final, es_final_finito=es_final)
                if not es_final:
                    time.sleep(pausa_seg)
        else:
            while len(sim["t"]) < n_total:
                avanzar_paso()
            render_frame(0.0, T_total, mostrar_cursor=False, es_final_finito=True)
        st.session_state["sim_running"] = False
    else:
        if not sim["t"]:
            avanzar_paso()
        t_max = sim["t"][-1]
        render_frame(0.0, max(T_total, t_max), mostrar_cursor=False, es_final_finito=(len(sim["t"]) >= n_total))

plt.close(fig)