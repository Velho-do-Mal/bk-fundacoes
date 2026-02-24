#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
BK Fundações v2.0 — Cálculo de Fundações para Subestações

Autor: Márcio Knopp (BK Engenharia e Tecnologia)

Módulos:
  1. Tubulão Curto (Grenoble / Sulzberger / Cone)
  2. Sapata Isolada / Radier
  3. Sapata Corrida 2 Pedestais
  4. Base / Bacia de Transformador

Correções v2.0:
  - Remoção do fator 3,65 espúrio na capacidade vertical (tubulão)
  - fyd corrigido: 500 MPa → kgf/cm² com γs=1,15
  - fctk,inf conforme NBR 6118 §8.2.5
  - Cisalhamento (punção) com perímetro crítico a d/2 da face do pilar
  - Tensão na base trafo: usa área do radier (não dos pedestais)
  - Peso da brita corrigido (camada de 5 cm, não volume do radier)
  - Lista de materiais incluída em todas as fundações
  - Layout BK padronizado com Plotly + paleta corporativa
  - Navegação por abas com ícones (sem radio buttons)

Normas de referência:
  NBR 6122:2022 – Projeto e execução de fundações
  NBR 6118:2023 – Projeto de estruturas de concreto
  NBR 6123:1988 – Forças devidas ao vento em edificações
  NBR 13231:2015 – Proteção contra incêndio em SE elétricas
  Cintra & Aoki – Fundações por estacas (2010)
  Velloso & Lopes – Fundações (2010)

Framework: Streamlit
"""

import math
import numpy as np
from datetime import datetime
from typing import Dict, Any, List, Tuple

import streamlit as st
import plotly.graph_objs as go
import plotly.express as px
from plotly.subplots import make_subplots

# ===========================================================================
# PALETA BK — consistente com BK Planejamento Estratégico
# ===========================================================================
BK_BLUE       = "#1565C0"
BK_BLUE_LIGHT = "#42A5F5"
BK_TEAL       = "#00897B"
BK_GREEN      = "#43A047"
BK_ORANGE     = "#FB8C00"
BK_RED        = "#E53935"
BK_PURPLE     = "#7B1FA2"
BK_GRAY       = "#546E7A"
BK_BG         = "#F0F4F8"
BK_CARD       = "#FFFFFF"
BK_DARK       = "#0D1B2A"

PLOTLY_TEMPLATE = "plotly_white"
PLOTLY_COLORS = [BK_BLUE, BK_TEAL, BK_GREEN, BK_ORANGE, BK_RED, BK_PURPLE]

# CSS global BK
BK_CSS = """
<style>
    .section-title {
        font-size: 1.4rem;
        font-weight: 700;
        color: #1565C0;
        border-bottom: 3px solid #1565C0;
        padding-bottom: 6px;
        margin-bottom: 18px;
    }
    .metric-card {
        background: #FFFFFF;
        border-radius: 12px;
        border-left: 4px solid #1565C0;
        padding: 14px 18px;
        margin-bottom: 12px;
        box-shadow: 0 2px 8px rgba(0,0,0,0.06);
    }
    .ok-tag { color: #43A047; font-weight: bold; }
    .nok-tag { color: #E53935; font-weight: bold; }
    .header-box {
        border: 1px solid #ddd;
        padding: 14px;
        margin-bottom: 16px;
        background: linear-gradient(135deg, #F0F4F8 0%, #ffffff 100%);
        border-radius: 8px;
    }
    footer {
        text-align: center;
        color: #94A3B8;
        font-size: 12px;
        padding: 10px;
    }
    /* Estilização das tabs */
    div[data-testid="stTabs"] button[data-baseweb="tab"] {
        font-size: 1.05rem;
        font-weight: 600;
    }
</style>
"""


def _fig_layout(fig, height=400, title=None):
    """Aplica layout BK padrão a um figure Plotly."""
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        height=height,
        title=dict(text=title, font=dict(size=14, color=BK_DARK)) if title else None,
        font=dict(family="Arial, Helvetica, sans-serif", size=12, color=BK_DARK),
        paper_bgcolor="rgba(0,0,0,0)",
        plot_bgcolor="rgba(240,244,248,0.5)",
        margin=dict(l=40, r=20, t=50, b=40),
    )
    return fig


# ===========================================================================
# CONSTANTES DE ENGENHARIA
# ===========================================================================
# Conversão MPa → kgf/cm²
MPA_TO_KGFCM2 = 10.1972

# Peso específico do aço (kg/m³)
GAMMA_ACO = 7850.0

# Bitolas comerciais (mm) e suas áreas (cm²)
BITOLAS_COMERCIAIS = {
    5.0: 0.196, 6.3: 0.312, 8.0: 0.503, 10.0: 0.785,
    12.5: 1.227, 16.0: 2.011, 20.0: 3.142, 25.0: 4.909,
    32.0: 8.042, 40.0: 12.566,
}


def area_barra_cm2(bitola_mm: float) -> float:
    """Área de uma barra de aço (cm²) a partir da bitola em mm."""
    return math.pi * (bitola_mm / 10.0) ** 2 / 4.0


def peso_aco_kg(area_cm2: float, comprimento_m: float) -> float:
    """Peso de barras de aço em kg."""
    return area_cm2 * 1e-4 * comprimento_m * GAMMA_ACO


# ===========================================================================
# FUNÇÕES DE CÁLCULO — TUBULÃO CURTO
# ===========================================================================

def calcula_tubulao_curto(params: dict) -> dict:
    """
    Cálculo de tubulão curto a céu aberto (sem alargamento de base).

    Métodos de verificação:
      - Capacidade de carga vertical: σ_adm = NSPT/5 (Terzaghi simplificado)
      - Grenoble (capacidade lateral + ponta)
      - Sulzberger (estabilidade ao tombamento)
      - Cone de arrancamento
      - Cisalhamento no fuste: NBR 6118 §17.4

    Unidades: m, kgf, kgf/cm², kgf/m²
    """
    NSPT = params["NSPT"]
    H1 = params["H1"]
    H2 = params["H2"]
    H3 = params["H3"]
    D = params["D"]
    N_bases = params["N_bases"]

    H_total = params["H_total"]
    H_equip = params["H_equip"]
    L_est_equip = params["L_est_equip"]

    fck = params["fck"]
    cobrimento_arm_cm = params["cobrimento_arm_cm"]
    Peso_Total = params["Peso_Total"]
    V_kmh = params["V_kmh"]
    S1 = params["S1"]
    S2 = params["S2"]
    S3 = params["S3"]

    Tcabo = params["Tcabo"]
    Ncabos = params["Ncabos"]
    Angulo_tracao_graus = params["Angulo_tracao_graus"]
    H_tracionamento = params["H_tracionamento"]
    F_ext = params["F_ext"]

    Solo = params["Solo"]
    y_agua = params["y_agua"]
    c_solo = params["c_solo"]
    ang_atrito = params["ang_atrito"]

    bitola_N1_mm = params["bitola_N1_mm"]
    bitola_N2_mm = params["bitola_N2_mm"]
    espac_N1_m = params["espac_N1_m"]
    espac_N2_m = params["espac_N2_m"]

    fa_grenoble = params["fa_grenoble"]
    gamma_conc = params["gamma_conc"]

    # ── 1. Tensão admissível do solo (kgf/cm²) ──
    # Ref: correlação empírica Terzaghi & Peck, simplificada
    oadm = NSPT / 5.0

    # ── 2. Geometria ──
    H = H1 + H2 + H3
    raio = D / 2.0
    Sfund = math.pi * raio ** 2           # área da base (m²)
    Pfund = 2.0 * math.pi * raio          # perímetro (m)
    Volume_concreto = Sfund * H            # fuste cilíndrico (m³)
    Hestrutura = H_total - H_equip
    A_proj = H_total * L_est_equip         # área projetada ao vento (m²)

    Peso_concreto = Volume_concreto * gamma_conc  # kgf

    # ── 3. Concreto — NBR 6118:2023 ──
    # fcd = fck / γc   (γc = 1,4)
    fcd = (fck * MPA_TO_KGFCM2) / 1.4                       # kgf/cm²

    # fctk,inf = 0.7 * fctm;  fctm = 0.3 * fck^(2/3)  (MPa)
    # Ref: NBR 6118 §8.2.5
    fctm_mpa = 0.3 * fck ** (2.0 / 3.0)                     # MPa
    fctk_inf_mpa = 0.7 * fctm_mpa                            # MPa
    fct = fctk_inf_mpa * MPA_TO_KGFCM2                       # kgf/cm²

    # fyd — aço CA-50: fyk=500 MPa, γs=1,15
    fyd = (500.0 * MPA_TO_KGFCM2) / 1.15                    # kgf/cm²  ≈ 4433

    # Cisalhamento atuante no fuste (NBR 6118 §17.4)
    # τwd = Vsd / (π * D * H)   onde Vsd ≈ 1,4 * Peso_Total (ELU)
    Vsd = 1.4 * Peso_Total
    area_cisalhamento_cm2 = math.pi * (D * 100.0) * (H * 100.0)
    twd = Vsd / area_cisalhamento_cm2 if area_cisalhamento_cm2 > 0 else 0.0

    # τRd2 = 0.27 * αv * fcd   (resistência das diagonais de compressão)
    # αv = (1 - fck/250)   — NBR 6118 §17.4.2.2
    alpha_v = 1.0 - fck / 250.0
    tc = 0.27 * alpha_v * fcd                                # kgf/cm²
    verif_cisalhamento_ok = twd <= tc

    # ── 4. Solo efetivo ──
    y_nat = Solo
    ys = y_nat - y_agua                                       # peso específico submerso

    # ── 5. Ações: vento (NBR 6123) e tração ──
    H_vento = H_total / 2.0
    V_ms = V_kmh / 3.6
    vk = V_ms * S1 * S2 * S3
    q = 0.613 * vk ** 2                                       # pressão dinâmica (N/m²)

    F_xvento = (q * A_proj / max(N_bases, 1)) * 0.101972     # N → kgf
    Mvento = H_vento * F_xvento                                # kgf·m

    Tcabos_total = (Tcabo * Ncabos) / max(N_bases, 1)
    TcabosX = Tcabos_total * math.cos(math.radians(Angulo_tracao_graus))
    TcabosY = Tcabos_total * math.sin(math.radians(Angulo_tracao_graus))

    McabosX = TcabosX * H_tracionamento
    McabosY = TcabosY * H_tracionamento
    Mfext = F_ext * H_total

    Mtotal_y = Mvento + Mfext + McabosY
    Mtotal_x = McabosX

    F_x = Mtotal_x / H_total if H_total != 0 else 0.0
    F_y = Mtotal_y / H_total if H_total != 0 else 0.0
    M_z = F_y * (H_vento / 2.0)

    # ── 6. Método de Grenoble ──
    ang_atrito_rad = math.radians(ang_atrito)
    Kp = (1.0 + math.sin(ang_atrito_rad)) / (1.0 - math.sin(ang_atrito_rad))
    k = (Kp * ys + 2.0 * c_solo * math.sqrt(Kp)) / D

    E = 2.5e6   # módulo de elasticidade do concreto (kgf/m²) — estimativa
    I = (math.pi / 64.0) * D ** 4    # momento de inércia do fuste (m⁴)

    M_max = (k * H ** 4) / (8.0 * E * I) + M_z

    Psu = (fa_grenoble / 10000.0) * math.pi * raio ** 2 * c_solo + (
        k * H * math.pi * raio ** 2
    )
    cond_grenoble_ok = (Tcabos_total + F_x) < Psu

    # ── 7. Método de Sulzberger ──
    D_cm = D * 100.0
    Rd_vertical = oadm * math.pi * D_cm ** 2 / 4.0            # kgf (oadm em kgf/cm²)
    denom_sulz = Tcabos_total + F_xvento
    FS_sulzberger = Rd_vertical / denom_sulz if denom_sulz > 0 else float("inf")
    cond_sulzberger_ok = FS_sulzberger >= 1.5

    # ── 8. Cone de arrancamento ──
    V_solo = math.pi * raio ** 2 * H
    A_c = math.pi * D ** 2 / 4.0
    Ra = ys * V_solo + c_solo * A_c
    cond_cone_ok = Ra > (Tcabos_total + F_x)

    # ── 9. Capacidade vertical ──
    Rz_vertical = Peso_Total + Peso_concreto
    # CORREÇÃO v2.0: removido fator 3,65 espúrio
    cap_vertical = oadm * Sfund * 10000.0                      # kgf
    FS_vertical_solo = cap_vertical / Rz_vertical if Rz_vertical > 0 else float("inf")

    # ── 10. Insumos ──
    espessura_brita = 0.05  # m (5 cm de brita)
    brita = Sfund * espessura_brita
    escavacao = Volume_concreto + brita

    # ── 11. Armaduras (pré-dimensionamento) ──
    cobrimento_m = cobrimento_arm_cm / 100.0
    D_efetivo = D - 2.0 * cobrimento_m
    H_efetivo = H - 2.0 * cobrimento_m

    area_barra_N1_cm2 = area_barra_cm2(bitola_N1_mm)
    area_barra_N2_cm2 = area_barra_cm2(bitola_N2_mm)

    M_solicitado_kgf_cm = M_z * 100.0
    d_cm = H_efetivo * 100.0
    z_cm = 0.9 * d_cm if d_cm > 0 else 1.0

    As_N1_cm2 = M_solicitado_kgf_cm / (fyd * z_cm) if (fyd * z_cm) > 0 else 0.0

    circ_efetiva = math.pi * D_efetivo
    num_barras_N1 = max(3, int(circ_efetiva / espac_N1_m)) if espac_N1_m > 0 else 3
    As_total_N1_cm2 = num_barras_N1 * area_barra_N1_cm2

    num_estribos = max(2, int(H_efetivo / espac_N2_m)) if espac_N2_m > 0 else 2
    comprimento_estribo = math.pi * D_efetivo
    area_total_N2_cm2 = (
        num_estribos * comprimento_estribo * area_barra_N2_cm2 / H_efetivo
        if H_efetivo > 0 else 0.0
    )
    As_N2_cm2 = area_total_N2_cm2

    comprimento_N1_m = H_efetivo + 0.10
    comprimento_N2_m = comprimento_estribo + 0.30

    # ── 12. Lista de Materiais ──
    peso_aco_N1_kg = peso_aco_kg(num_barras_N1 * area_barra_N1_cm2, comprimento_N1_m)
    peso_aco_N2_kg = peso_aco_kg(num_estribos * area_barra_N2_cm2, comprimento_N2_m)
    peso_aco_total_kg = peso_aco_N1_kg + peso_aco_N2_kg

    lista_materiais = {
        "concreto_m3": round(Volume_concreto, 3),
        "brita_m3": round(brita, 3),
        "escavacao_m3": round(escavacao, 3),
        "aco_N1_descricao": f"{num_barras_N1}Ø{bitola_N1_mm:.1f} c={comprimento_N1_m:.2f}m",
        "aco_N1_kg": round(peso_aco_N1_kg, 2),
        "aco_N2_descricao": f"{num_estribos}Ø{bitola_N2_mm:.1f} c={comprimento_N2_m:.2f}m",
        "aco_N2_kg": round(peso_aco_N2_kg, 2),
        "aco_total_kg": round(peso_aco_total_kg, 2),
        "forma_m2": round(Pfund * H + 2 * Sfund, 2),
    }

    resultados = {
        "oadm": oadm, "H": H, "Sfund": Sfund, "Pfund": Pfund,
        "Volume_concreto": Volume_concreto, "Hestrutura": Hestrutura,
        "A_proj": A_proj, "fcd": fcd, "fct": fct, "fyd": fyd,
        "twd": twd, "tc": tc, "verif_cisalhamento_ok": verif_cisalhamento_ok,
        "H_vento": H_vento, "V_ms": V_ms, "vk": vk, "q": q,
        "F_xvento": F_xvento, "Mvento": Mvento,
        "Tcabos_total": Tcabos_total,
        "TcabosX": TcabosX, "TcabosY": TcabosY,
        "McabosX": McabosX, "McabosY": McabosY,
        "Mfext": Mfext, "Mtotal_x": Mtotal_x, "Mtotal_y": Mtotal_y,
        "F_x": F_x, "F_y": F_y, "M_z": M_z,
        "ys": ys, "Kp": Kp, "k": k, "E": E, "I": I,
        "M_max": M_max, "Psu": Psu, "cond_grenoble_ok": cond_grenoble_ok,
        "FS_sulzberger": FS_sulzberger, "cond_sulzberger_ok": cond_sulzberger_ok,
        "Ra": Ra, "cond_cone_ok": cond_cone_ok,
        "brita": brita, "escavacao": escavacao,
        "D_efetivo": D_efetivo, "H_efetivo": H_efetivo,
        "bitola_N1_mm": bitola_N1_mm, "bitola_N2_mm": bitola_N2_mm,
        "num_barras_N1": num_barras_N1,
        "As_N1_cm2": As_N1_cm2, "As_total_N1_cm2": As_total_N1_cm2,
        "num_estribos": num_estribos, "As_N2_cm2": As_N2_cm2,
        "comprimento_N1_m": comprimento_N1_m, "comprimento_N2_m": comprimento_N2_m,
        "Peso_concreto": Peso_concreto,
        "Rz_vertical": Rz_vertical, "cap_vertical": cap_vertical,
        "FS_vertical_solo": FS_vertical_solo,
        "lista_materiais": lista_materiais,
    }
    return resultados


# ===========================================================================
# FUNÇÕES DE CÁLCULO — SAPATA / RADIER
# ===========================================================================

def calcula_sapata(params: dict) -> dict:
    """
    Sapata isolada retangular com pedestal centralizado.

    Verificações:
      - Tensões no solo (excentricidade, σ_max ≤ σ_adm, σ_min ≥ 0)
      - Punção (NBR 6118 §19.5)
      - Altura geométrica mínima (biela a 45°)
      - Armadura de flexão (método simplificado)

    Unidades: m, kgf, kgf/cm², kgf/m²
    """
    Px = params["Px"]; Py = params["Py"]; Pz = params["Pz"]
    Sx = params["Sx"]; Sy = params["Sy"]; Sz = params["Sz"]

    B = Sx; L = Sy
    Abase = B * L
    Volume_concreto = Px * Py * Pz + Sx * Sy * Sz

    NSPT = params["NSPT"]
    oadm = NSPT / 5.0  # kgf/cm²

    H_total = params["H_total"]
    L_est_equip = params["L_est_equip"]
    A_vento = H_total * L_est_equip

    V_kmh = params["V_kmh"]
    S1 = params["S1"]; S2 = params["S2"]; S3 = params["S3"]
    H_tracionamento = params["H_tracionamento"]
    Tcabo = params["Tcabo"]; Ncabos = params["Ncabos"]
    Angulo_tracao = params["Angulo_tracao"]
    F_ext = params["F_ext"]

    fck = params["fck"]
    cobrimento_cm = params["cobrimento_cm"]
    Peso_Estrutura_Equip = params["Peso_Estrutura_Equip"]
    gamma_conc = params["gamma_conc"]

    Solo = params["Solo"]; y_agua = params["y_agua"]

    H_estrutura = H_total
    H_livre_vento = H_estrutura / 2.0

    # ── Vento (NBR 6123) ──
    V_ms = V_kmh / 3.6
    vk = V_ms * S1 * S2 * S3
    q = 0.613 * vk ** 2
    F_yvento = q * A_vento * 0.101972   # N → kgf
    Mvento = H_livre_vento * F_yvento

    # ── Cabos ──
    Tcabos = Tcabo * Ncabos
    TcabosX = Tcabos * math.cos(math.radians(Angulo_tracao))
    TcabosY = Tcabos * math.sin(math.radians(Angulo_tracao))
    McabosX = TcabosX * H_tracionamento
    McabosY = TcabosY * H_tracionamento
    Mfext = F_ext * H_estrutura

    Mtotal_y = Mvento + Mfext + McabosY
    Mtotal_x = McabosX

    F_x = Mtotal_x / H_estrutura if H_estrutura > 0 else 0.0
    F_y = Mtotal_y / H_estrutura if H_estrutura > 0 else 0.0

    # ── Concreto (NBR 6118) ──
    fcd = (fck * MPA_TO_KGFCM2) / 1.4
    fctm_mpa = 0.3 * fck ** (2.0 / 3.0)
    fctk_inf_mpa = 0.7 * fctm_mpa
    fct = fctk_inf_mpa * MPA_TO_KGFCM2
    fyd = (500.0 * MPA_TO_KGFCM2) / 1.15

    # ── Pesos ──
    Peso_concreto = Volume_concreto * gamma_conc
    Peso_Total = Peso_Estrutura_Equip + Peso_concreto

    # ── Tensões ──
    e = Mtotal_y / Peso_Total if Peso_Total > 0 else 0.0
    sigma_sup = (Peso_Total / Abase) + (6.0 * Mtotal_y) / (B * L ** 2)
    sigma_inf = (Peso_Total / Abase) - (6.0 * Mtotal_y) / (B * L ** 2)
    sigma_sup_kgfcm2 = sigma_sup / 10000.0
    sigma_inf_kgfcm2 = sigma_inf / 10000.0

    e_lim = B / 6.0
    excentricidade_ok = e <= e_lim
    tensao_sup_ok = sigma_sup_kgfcm2 <= oadm
    tensao_inf_ok = sigma_inf_kgfcm2 >= 0.0

    om = Peso_Total / Abase
    Wx = (B * L ** 2) / 6.0
    Wy = (L * B ** 2) / 6.0
    sigma_Mx = Mtotal_x / Wx if Wx > 0 else 0.0
    sigma_My = Mtotal_y / Wy if Wy > 0 else 0.0
    omax = om + sigma_Mx + sigma_My
    omin = om - sigma_Mx - sigma_My
    oadm_m2 = oadm * 10000.0
    omax_ok = omax <= oadm_m2
    omin_ok = omin >= 0.0

    # ── Punção (NBR 6118 §19.5) — perímetro crítico a d/2 ──
    cobrimento_m = cobrimento_cm / 100.0
    d_v = Sz - cobrimento_m - 0.01                           # altura útil (m)
    d_v = max(d_v, 0.05)

    # Perímetro crítico C' a d/2 da face do pilar
    u_critico = 2.0 * (Px + Py) + 2.0 * math.pi * d_v       # m
    # αv = (1 - fck/250)
    alpha_v = 1.0 - fck / 250.0
    # τRd2 = 0.27 * αv * fcd   (verificação da diagonal comprimida)
    trd = 0.27 * alpha_v * fcd                                # kgf/cm²

    v = Peso_Total / (u_critico * d_v * 10000.0) if (u_critico * d_v) > 0 else 0.0
    cisalhamento_ok = v <= trd

    # ── Altura geométrica mínima (biela a 45°) ──
    Hsapata = (Sx - Px) / (2.0 * math.tan(math.radians(45.0))) if Sx > Px else 0.0
    altura_ok = Sz >= Hsapata

    # ── FS vertical ──
    cap_vertical = oadm * Abase * 10000.0
    FS_vertical = cap_vertical / Peso_Total if Peso_Total > 0 else float("inf")

    # ── Distribuição de tensões (gráfico) ──
    Lx = Sx; By = Sy
    A_area = B * L
    Ix = (By * Lx ** 3) / 12.0
    Iy = (Lx * By ** 3) / 12.0

    # ── Armaduras (NBR 6118 — método simplificado) ──
    a_x = max((B - Px) / 2.0, 0.0)
    a_y = max((L - Py) / 2.0, 0.0)
    q_max = sigma_sup if sigma_sup > 0 else om
    M_x_kgfm = q_max * a_x ** 2 / 2.0
    M_y_kgfm = q_max * a_y ** 2 / 2.0

    d_x_cm = max((Sz - cobrimento_m - 0.005) * 100.0, 1.0)
    d_y_cm = max((Sz - cobrimento_m - 0.005) * 100.0, 1.0)
    M_x_kgfcm = M_x_kgfm * 100.0
    M_y_kgfcm = M_y_kgfm * 100.0

    def calc_As(M_kgfcm, d_cm):
        denom = 0.85 * d_cm * fcd
        return M_kgfcm / denom if denom > 0 else 0.0

    As_x = calc_As(M_x_kgfcm, d_x_cm)
    As_y = calc_As(M_y_kgfcm, d_y_cm)

    bw_cm = 100.0
    As_min_x = 0.0015 * bw_cm * d_x_cm
    As_min_y = 0.0015 * bw_cm * d_y_cm
    As_max = 0.04 * bw_cm * min(d_x_cm, d_y_cm)

    # ── Lista de materiais ──
    # Armadura total para toda a sapata
    As_adotado_x = max(As_x, As_min_x)  # cm²/m
    As_adotado_y = max(As_y, As_min_y)  # cm²/m
    peso_aco_x_kg = peso_aco_kg(As_adotado_x * L, Sx)  # total na direção X
    peso_aco_y_kg = peso_aco_kg(As_adotado_y * B, Sy)  # total na direção Y
    forma_m2 = 2 * (B * L) + 2 * (B + L) * Sz + 2 * (Px + Py) * Pz

    lista_materiais = {
        "concreto_m3": round(Volume_concreto, 3),
        "escavacao_m3": round(Abase * (Sz + 0.05), 3),
        "brita_m3": round(Abase * 0.05, 3),
        "aco_dir_x_cm2m": round(As_adotado_x, 2),
        "aco_dir_y_cm2m": round(As_adotado_y, 2),
        "aco_total_kg": round(peso_aco_x_kg + peso_aco_y_kg, 2),
        "forma_m2": round(forma_m2, 2),
    }

    resultados = {
        "Px": Px, "Py": Py, "Pz": Pz,
        "Sx": Sx, "Sy": Sy, "Sz": Sz,
        "B": B, "L": L, "Abase": Abase,
        "Volume_concreto": Volume_concreto,
        "NSPT": NSPT, "oadm": oadm,
        "H_total": H_total, "L_est_equip": L_est_equip, "A_vento": A_vento,
        "V_kmh": V_kmh, "V_ms": V_ms, "vk": vk, "q": q,
        "F_yvento": F_yvento, "Mvento": Mvento,
        "Tcabos": Tcabos,
        "TcabosX": TcabosX, "TcabosY": TcabosY,
        "McabosX": McabosX, "McabosY": McabosY,
        "Mfext": Mfext, "Mtotal_x": Mtotal_x, "Mtotal_y": Mtotal_y,
        "F_x": F_x, "F_y": F_y,
        "fcd": fcd, "trd": trd, "fct": fct, "fyd": fyd,
        "Peso_concreto": Peso_concreto,
        "Peso_Estrutura_Equip": Peso_Estrutura_Equip,
        "Peso_Total": Peso_Total,
        "e": e, "e_lim": e_lim,
        "sigma_sup": sigma_sup, "sigma_inf": sigma_inf,
        "sigma_sup_kgfcm2": sigma_sup_kgfcm2, "sigma_inf_kgfcm2": sigma_inf_kgfcm2,
        "excentricidade_ok": excentricidade_ok,
        "tensao_sup_ok": tensao_sup_ok, "tensao_inf_ok": tensao_inf_ok,
        "om": om, "Wx": Wx, "Wy": Wy,
        "sigma_Mx": sigma_Mx, "sigma_My": sigma_My,
        "omax": omax, "omin": omin, "oadm_m2": oadm_m2,
        "omax_ok": omax_ok, "omin_ok": omin_ok,
        "u": u_critico, "v": v, "cisalhamento_ok": cisalhamento_ok,
        "Hsapata": Hsapata, "altura_ok": altura_ok,
        "cap_vertical": cap_vertical, "FS_vertical": FS_vertical,
        "Lx": Lx, "By": By, "A_area": A_area, "Ix": Ix, "Iy": Iy,
        "As_x": As_x, "As_y": As_y,
        "As_min_x": As_min_x, "As_min_y": As_min_y, "As_max": As_max,
        "Solo": Solo, "y_agua": y_agua,
        "lista_materiais": lista_materiais,
    }
    return resultados


# ===========================================================================
# FUNÇÕES DE CÁLCULO — SAPATA CORRIDA 2 PEDESTAIS
# ===========================================================================

def calcula_sapata_corrida_duplo(params: dict) -> dict:
    """
    Sapata corrida com dois pedestais.

    Verificações: excentricidade, tensões, cisalhamento, altura mínima.
    Unidades: m, kgf, kgf/cm², kgf/m²
    """
    Sx = params["Sx"]; Sy = params["Sy"]; Sz = params["Sz"]
    Px = params["Px"]; Py = params["Py"]; Pz = params["Pz"]
    d_eixo_eixo = params["d_eixo_eixo"]

    NSPT = params["NSPT"]
    oadm = NSPT / 5.0
    sigma_adm = oadm * 10000.0

    fck = params["fck"]
    cobrimento_cm = params["cobrimento_cm"]
    gamma_conc = params["gamma_conc"]

    H_estrutura = params["H_estrutura"]
    A_vento = params["A_vento"]
    V_kmh = params["V_kmh"]
    S1 = params["S1"]; S2 = params["S2"]; S3 = params["S3"]
    Nbases = max(params["Nbases"], 1)
    Peso_equip = params["Peso_equip"]

    # ── Volumes e pesos ──
    V_sapata = Sx * Sy * Sz
    V_pedestais = 2.0 * Px * Py * Pz
    V_total = V_sapata + V_pedestais
    peso_sapata = V_sapata * gamma_conc
    peso_pedestais = V_pedestais * gamma_conc
    peso_total_concreto = peso_sapata + peso_pedestais
    Peso_total_aplicado = peso_total_concreto + Peso_equip

    # ── Vento ──
    V_ms = V_kmh / 3.6
    vk = V_ms * S1 * S2 * S3
    q = 0.613 * vk ** 2
    F_xvento = (q * A_vento / Nbases) * 0.101972
    Mvento = (H_estrutura / 2.0) * F_xvento

    # ── Tensões ──
    Abase = Sx * Sy
    o_med = Peso_total_aplicado / Abase
    Wx = (Sx * Sy ** 2) / 6.0
    Wy = (Sy * Sx ** 2) / 6.0
    sigma_Mx = 0.0
    sigma_My = Mvento / Wy if Wy > 0 else 0.0
    sigma_max = o_med + sigma_Mx + sigma_My
    sigma_min = o_med - sigma_Mx - sigma_My

    e = Mvento / Peso_total_aplicado if Peso_total_aplicado > 0 else 0.0
    e_lim = Sx / 6.0
    exc_ok = e <= e_lim
    tensao_max_ok = sigma_max <= sigma_adm
    tensao_min_ok = sigma_min >= 0.0

    # ── Cisalhamento (NBR 6118) ──
    fcd = (fck * MPA_TO_KGFCM2) / 1.4
    alpha_v = 1.0 - fck / 250.0
    trd = 0.27 * alpha_v * fcd

    cobrimento_m = cobrimento_cm / 100.0
    d_v = max(Sz - cobrimento_m - 0.01, 0.05)
    # Perímetro crítico para 2 pedestais
    u = 2.0 * (Px + Py) + 2.0 * math.pi * d_v   # por pedestal
    u_total = 2.0 * u                              # dois pedestais
    v = Peso_total_aplicado / (u_total * d_v * 10000.0) if (u_total * d_v) > 0 else 0.0
    cisalhamento_ok = v <= trd

    # ── Altura geométrica ──
    Hmin = (Sx - Px) / 2.0 if Sx > Px else 0.0
    altura_ok = Sz >= Hmin

    # ── Armaduras ──
    fyd = (500.0 * MPA_TO_KGFCM2) / 1.15
    d_util_cm = max((Sz - cobrimento_m - 0.005) * 100.0, 1.0)
    a_x = max((Sx - Px) / 2.0, 0.0)
    a_y = max((Sy - 2 * Py) / 2.0, 0.0)
    q_dim = sigma_max if sigma_max > 0 else o_med
    M_x_kgfcm = q_dim * a_x ** 2 / 2.0 * 100.0
    M_y_kgfcm = q_dim * a_y ** 2 / 2.0 * 100.0
    As_x = M_x_kgfcm / (0.85 * d_util_cm * fcd) if (d_util_cm * fcd) > 0 else 0.0
    As_y = M_y_kgfcm / (0.85 * d_util_cm * fcd) if (d_util_cm * fcd) > 0 else 0.0
    As_min = 0.0015 * 100.0 * d_util_cm

    As_adotado_x = max(As_x, As_min)
    As_adotado_y = max(As_y, As_min)
    peso_aco_total_kg = (
        peso_aco_kg(As_adotado_x * Sy, Sx)
        + peso_aco_kg(As_adotado_y * Sx, Sy)
    )

    # ── Grade de tensões (gráfico) ──
    x_grid, y_grid = np.meshgrid(
        np.linspace(0.0, Sx, 30), np.linspace(0.0, Sy, 30)
    )
    Iy_y = (Sx * Sy ** 3) / 12.0 if Sy > 0 else 1.0
    sigma_grid = o_med + (Mvento * (y_grid - Sy / 2.0) / Iy_y)

    # ── Lista de materiais ──
    forma_m2 = 2 * (Sx * Sy) + 2 * (Sx + Sy) * Sz + 2 * 2 * (Px + Py) * Pz
    lista_materiais = {
        "concreto_m3": round(V_total, 3),
        "escavacao_m3": round(Abase * (Sz + 0.05), 3),
        "brita_m3": round(Abase * 0.05, 3),
        "aco_dir_x_cm2m": round(As_adotado_x, 2),
        "aco_dir_y_cm2m": round(As_adotado_y, 2),
        "aco_total_kg": round(peso_aco_total_kg, 2),
        "forma_m2": round(forma_m2, 2),
    }

    resultados = {
        "Sx": Sx, "Sy": Sy, "Sz": Sz,
        "Px": Px, "Py": Py, "Pz": Pz,
        "d_eixo_eixo": d_eixo_eixo,
        "NSPT": NSPT, "fck": fck, "cobrimento_cm": cobrimento_cm,
        "gamma_conc": gamma_conc,
        "H_estrutura": H_estrutura, "A_vento": A_vento,
        "V_kmh": V_kmh, "S1": S1, "S2": S2, "S3": S3,
        "Nbases": Nbases, "Peso_equip": Peso_equip,
        "V_sapata": V_sapata, "V_pedestais": V_pedestais, "V_total": V_total,
        "peso_sapata": peso_sapata, "peso_pedestais": peso_pedestais,
        "peso_total_concreto": peso_total_concreto,
        "Peso_total_aplicado": Peso_total_aplicado,
        "oadm": oadm, "sigma_adm": sigma_adm,
        "Abase": Abase, "o_med": o_med,
        "Wx": Wx, "Wy": Wy,
        "sigma_Mx": sigma_Mx, "sigma_My": sigma_My,
        "sigma_max": sigma_max, "sigma_min": sigma_min,
        "e": e, "e_lim": e_lim,
        "excentricidade_ok": exc_ok,
        "tensao_max_ok": tensao_max_ok, "tensao_min_ok": tensao_min_ok,
        "fcd": fcd, "trd": trd,
        "u": u_total, "d_v": d_v, "v": v, "cisalhamento_ok": cisalhamento_ok,
        "Hmin": Hmin, "altura_ok": altura_ok,
        "V_ms": V_ms, "vk": vk, "q": q,
        "F_xvento": F_xvento, "Mvento": Mvento,
        "x_grid": x_grid, "y_grid": y_grid, "sigma_grid": sigma_grid,
        "As_x": As_x, "As_y": As_y, "As_min": As_min,
        "lista_materiais": lista_materiais,
    }
    return resultados


# ===========================================================================
# FUNÇÕES DE CÁLCULO — BASE / BACIA TRANSFORMADOR
# ===========================================================================

def calcula_base_bacia_trafo(params: dict) -> dict:
    """
    Base / bacia de transformador pesado com radier + 2 pedestais.

    Verificações:
      - Tensão no solo em 3 casos de carregamento
      - Necessidade de estacas
      - Bacia de contenção (NBR 13231)

    Unidades: tf, m, kgf/cm²
    """
    Peso_transformador_tf = params["Peso_transformador_tf"]
    Volume_oleo_litros = params["Volume_oleo_litros"]
    sigma_adm_superficie = params["sigma_adm_superficie"]
    sigma_adm_profundidade = params["sigma_adm_profundidade"]
    profundidade_escavacao = params["profundidade_escavacao"]
    Densidade_brita_tf_m3 = params["Densidade_brita_tf_m3"]
    densidade_concreto_tf_m3 = params["densidade_concreto_tf_m3"]

    L_radier_principal = params["L_radier_principal"]
    W_radier_principal = params["W_radier_principal"]
    H_radier_principal = params["H_radier_principal"]
    L_pedestal = params["L_pedestal"]
    W_pedestal = params["W_pedestal"]
    H_pedestal = params["H_pedestal"]
    espacamento_entre_pedestais = params["espacamento_entre_pedestais"]

    Comprimento_bacia = params["Comprimento_bacia"]
    Largura_bacia = params["Largura_bacia"]
    Altura_bacia = params["Altura_bacia"]

    diametro_estaca = params["diametro_estaca"]
    profundidade_estaca = params["profundidade_estaca"]
    usar_blocos = params["usar_blocos"]

    # ── Geometria ──
    Area_radier_principal = L_radier_principal * W_radier_principal
    Area_radier_principal_cm2 = Area_radier_principal * 10000.0
    Area_pedestal_unitario = L_pedestal * W_pedestal

    Vol_radier_principal = Area_radier_principal * H_radier_principal
    Vol_pedestal = 2.0 * Area_pedestal_unitario * H_pedestal
    Vol_total_concreto = Vol_radier_principal + Vol_pedestal

    Peso_radier_principal_tf = Vol_radier_principal * densidade_concreto_tf_m3
    Peso_pedestal_tf = Vol_pedestal * densidade_concreto_tf_m3
    Peso_total_fundacao_tf = Peso_radier_principal_tf + Peso_pedestal_tf

    # CORREÇÃO v2.0: brita é camada de 5 cm sob o radier, não o volume inteiro
    espessura_brita_m = 0.05
    Peso_brita_tf = Area_radier_principal * espessura_brita_m * Densidade_brita_tf_m3

    Peso_total_tf = Peso_transformador_tf + Peso_total_fundacao_tf + Peso_brita_tf

    # CORREÇÃO v2.0: tensão média usa área do RADIER, não dos pedestais
    sigma_medio_kgfcm2 = (Peso_total_tf * 1000.0) / Area_radier_principal_cm2

    # ── Casos de momento ──
    casos = []
    M1 = 2.25 * Peso_transformador_tf / 2.0
    casos.append({"descricao": "Caso 1 – Curto-circuito (esforço eletrodinâmico)", "M_tf_m": M1})
    M2 = 1.25 * Peso_transformador_tf / 2.0
    casos.append({"descricao": "Caso 2 – Sismo / vento moderado", "M_tf_m": M2})
    M3 = Peso_transformador_tf + Peso_total_fundacao_tf * 0.8
    casos.append({"descricao": "Caso 3 – Evento extremo (combinação desfavorável)", "M_tf_m": M3})

    # CORREÇÃO v2.0: módulo resistente e tensão usam área do radier
    W_resistente = W_radier_principal * L_radier_principal ** 2 / 6.0

    for c in casos:
        M = c["M_tf_m"]
        sigma_max_tf_m2 = (Peso_total_tf / Area_radier_principal) + (M / W_resistente)
        sigma_max_kgfcm2 = sigma_max_tf_m2 * 1000.0 / 10000.0
        c["sigma_max_kgfcm2"] = sigma_max_kgfcm2
        c["status"] = "ATENDIDO" if sigma_max_kgfcm2 <= sigma_adm_superficie else "EXCEDIDO"

    sigma_max_pior_kgfcm2 = max(c["sigma_max_kgfcm2"] for c in casos)

    # ── Estacas ──
    usar_estacas = any(c["status"] == "EXCEDIDO" for c in casos)
    num_estacas = 0; n_colunas = 0; n_linhas = 0
    capacidade_estaca_kgf = 0.0; carga_por_estaca_kgf = 0.0; FS_estacas = 0.0
    peso_total_aco_estacas_kg = 0.0
    Vol_total_blocos = 0.0; Peso_total_blocos_tf = 0.0; Peso_total_aco_blocos_kg = 0.0

    if usar_estacas:
        area_estaca = math.pi * (diametro_estaca / 2.0) ** 2
        # Capacidade via Decourt-Quaresma simplificado
        capacidade_estaca_kgf = sigma_adm_profundidade * 10000.0 * area_estaca * 16.5

        carga_total_kgf = Peso_total_tf * 1000.0
        FS = 1.4
        num_estacas = math.ceil((carga_total_kgf * FS) / capacidade_estaca_kgf)
        if num_estacas % 2 != 0:
            num_estacas += 1
        n_colunas = 2
        n_linhas = math.ceil(num_estacas / n_colunas)
        num_estacas = n_colunas * n_linhas
        carga_por_estaca_kgf = carga_total_kgf / num_estacas
        FS_estacas = capacidade_estaca_kgf / carga_por_estaca_kgf if carga_por_estaca_kgf > 0 else 0.0

        # Aço das estacas (0,8% da seção)
        area_aco_estaca_cm2 = 0.008 * math.pi * (diametro_estaca * 100.0) ** 2 / 4.0
        peso_aco_estaca_kg = area_aco_estaca_cm2 * 1e-4 * profundidade_estaca * GAMMA_ACO
        peso_total_aco_estacas_kg = peso_aco_estaca_kg * num_estacas

        if usar_blocos:
            altura_bloco = 0.50
            largura_bloco = diametro_estaca + 0.30
            comprimento_bloco = diametro_estaca + 0.30
            vol_bloco = comprimento_bloco * largura_bloco * altura_bloco
            peso_bloco_tf = vol_bloco * densidade_concreto_tf_m3
            area_aco_bloco_cm2 = 0.0015 * largura_bloco * 100.0 * altura_bloco * 100.0
            peso_aco_bloco_kg = area_aco_bloco_cm2 * 1e-4 * comprimento_bloco * GAMMA_ACO

            Vol_total_blocos = vol_bloco * num_estacas
            Peso_total_blocos_tf = peso_bloco_tf * num_estacas
            Peso_total_aco_blocos_kg = peso_aco_bloco_kg * num_estacas
            Vol_total_concreto += Vol_total_blocos

    # ── Bacia de contenção (NBR 13231) ──
    Area_bacia = Comprimento_bacia * Largura_bacia
    Volume_util_bacia_m3 = Area_bacia * Altura_bacia * 0.80
    target_volume_m3 = 0.20 * Volume_oleo_litros / 1000.0
    bacia_atende = Volume_util_bacia_m3 >= target_volume_m3

    # ── Aço da fundação direta ──
    area_aco_radier_cm2 = 0.0015 * (L_radier_principal * 100.0) * (H_radier_principal * 100.0)
    peso_aco_radier_kg = area_aco_radier_cm2 * 1e-4 * W_radier_principal * GAMMA_ACO * 2  # 2 dirs

    area_aco_pedestal_cm2 = 0.0020 * (L_pedestal * 100.0) * (H_pedestal * 100.0)
    peso_aco_pedestal_kg = area_aco_pedestal_cm2 * 1e-4 * W_pedestal * GAMMA_ACO * 2 * 2  # 2 ped, 2 dirs

    peso_total_aco_kg = (
        peso_aco_radier_kg + peso_aco_pedestal_kg
        + peso_total_aco_estacas_kg + Peso_total_aco_blocos_kg
    )

    tipo_fundacao = "Estacas" if usar_estacas else "Direta"

    resultados = {
        "Peso_transformador_tf": Peso_transformador_tf,
        "Volume_oleo_litros": Volume_oleo_litros,
        "sigma_adm_superficie": sigma_adm_superficie,
        "sigma_adm_profundidade": sigma_adm_profundidade,
        "profundidade_escavacao": profundidade_escavacao,
        "Densidade_brita_tf_m3": Densidade_brita_tf_m3,
        "densidade_concreto_tf_m3": densidade_concreto_tf_m3,
        "L_radier_principal": L_radier_principal,
        "W_radier_principal": W_radier_principal,
        "H_radier_principal": H_radier_principal,
        "L_pedestal": L_pedestal, "W_pedestal": W_pedestal,
        "H_pedestal": H_pedestal,
        "espacamento_entre_pedestais": espacamento_entre_pedestais,
        "Comprimento_bacia": Comprimento_bacia,
        "Largura_bacia": Largura_bacia, "Altura_bacia": Altura_bacia,
        "diametro_estaca": diametro_estaca,
        "profundidade_estaca": profundidade_estaca,
        "usar_blocos": usar_blocos,
        "Area_radier_principal_m2": Area_radier_principal,
        "Area_radier_principal_cm2": Area_radier_principal_cm2,
        "Area_pedestal_m2": 2.0 * Area_pedestal_unitario,
        "Vol_radier_principal_m3": Vol_radier_principal,
        "Vol_pedestal_m3": Vol_pedestal,
        "Vol_total_concreto_m3": Vol_total_concreto,
        "Vol_total_blocos_m3": Vol_total_blocos,
        "Peso_radier_principal_tf": Peso_radier_principal_tf,
        "Peso_pedestal_tf": Peso_pedestal_tf,
        "Peso_total_fundacao_tf": Peso_total_fundacao_tf,
        "Peso_brita_tf": Peso_brita_tf,
        "Peso_total_tf": Peso_total_tf,
        "sigma_medio_kgfcm2": sigma_medio_kgfcm2,
        "casos": casos,
        "sigma_max_pior_kgfcm2": sigma_max_pior_kgfcm2,
        "usar_estacas": usar_estacas,
        "num_estacas": num_estacas, "n_colunas": n_colunas, "n_linhas": n_linhas,
        "capacidade_estaca_kgf": capacidade_estaca_kgf,
        "carga_por_estaca_kgf": carga_por_estaca_kgf,
        "FS_estacas": FS_estacas,
        "peso_total_aco_estacas_kg": peso_total_aco_estacas_kg,
        "Peso_total_blocos_tf": Peso_total_blocos_tf,
        "Peso_total_aco_blocos_kg": Peso_total_aco_blocos_kg,
        "Area_bacia_m2": Area_bacia,
        "Volume_util_bacia_m3": Volume_util_bacia_m3,
        "target_volume_m3": target_volume_m3,
        "bacia_atende": bacia_atende,
        "peso_aco_radier_kg": peso_aco_radier_kg,
        "peso_aco_pedestal_kg": peso_aco_pedestal_kg,
        "peso_total_aco_kg": peso_total_aco_kg,
        "tipo_fundacao": tipo_fundacao,
    }
    return resultados


# ===========================================================================
# FUNÇÕES DE PLOTAGEM — PLOTLY
# ===========================================================================

def plot_tubulao_3d_plotly(D: float, H: float):
    """Modelo 3D do tubulão cilíndrico com Plotly."""
    r = D / 2.0
    theta = np.linspace(0, 2 * np.pi, 40)
    z = np.linspace(0, H, 30)
    Theta, Z = np.meshgrid(theta, z)
    X = r * np.cos(Theta)
    Y = r * np.sin(Theta)

    fig = go.Figure(data=[go.Surface(
        x=X, y=Y, z=Z,
        colorscale=[[0, BK_GRAY], [1, BK_BLUE_LIGHT]],
        showscale=False, opacity=0.85
    )])
    fig.update_layout(
        scene=dict(
            xaxis_title="X (m)", yaxis_title="Y (m)", zaxis_title="Z (m)",
            aspectmode="data"
        ),
        title="Modelo 3D — Tubulão Curto",
        height=450, margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def plot_tensoes_3d_plotly(oadm: float, D: float):
    """Distribuição de tensões (bulbo) no solo sob tubulão."""
    X, Y = np.meshgrid(np.linspace(-1, 1, 40), np.linspace(-1, 1, 40))
    Tensao = oadm * np.exp(-((X ** 2 + Y ** 2) / max(D, 0.1)))

    fig = go.Figure(data=[go.Surface(
        x=X, y=Y, z=Tensao,
        colorscale="YlOrRd", showscale=True,
        colorbar=dict(title="kgf/cm²"),
    )])
    fig.update_layout(
        scene=dict(
            xaxis_title="X (m)", yaxis_title="Y (m)",
            zaxis_title="Tensão (kgf/cm²)",
        ),
        title="Distribuição de Tensões no Solo",
        height=450, margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def plot_sapata_tensoes_plotly(res: dict):
    """Distribuição de tensões na base da sapata."""
    Lx = res["Lx"]; By = res["By"]
    A = res["A_area"]; Ix = res["Ix"]; Iy = res["Iy"]
    Peso_Total = res["Peso_Total"]
    Mvento = res["Mvento"]; Mtotal_x = res["Mtotal_x"]

    x, y = np.meshgrid(np.linspace(-Lx/2, Lx/2, 25), np.linspace(-By/2, By/2, 25))
    sigma = Peso_Total / A
    if Ix > 0: sigma = sigma + Mvento * y / Ix
    if Iy > 0: sigma = sigma + Mtotal_x * x / Iy

    fig = go.Figure(data=[go.Surface(
        x=x, y=y, z=sigma, colorscale="YlOrRd", showscale=True,
        colorbar=dict(title="kgf/m²"),
    )])
    fig.update_layout(
        scene=dict(
            xaxis_title="Largura (m)", yaxis_title="Comprimento (m)",
            zaxis_title="Tensão (kgf/m²)",
        ),
        title="Distribuição de Tensões na Sapata",
        height=450, margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def plot_tensoes_sapata_corrida_plotly(res: dict):
    """Distribuição de tensões na sapata corrida."""
    x = res["x_grid"]; y = res["y_grid"]; sigma = res["sigma_grid"]

    fig = go.Figure(data=[go.Surface(
        x=x, y=y, z=sigma, colorscale="YlOrRd", showscale=True,
        colorbar=dict(title="kgf/m²"),
    )])
    fig.update_layout(
        scene=dict(
            xaxis_title="X (m)", yaxis_title="Y (m)",
            zaxis_title="Tensão (kgf/m²)",
        ),
        title="Distribuição de Tensões — Sapata Corrida",
        height=450, margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def plot_tensoes_radier_trafo_plotly(res: dict):
    """Distribuição de tensões no radier da base do trafo (Caso 2)."""
    L = res["L_radier_principal"]; W = res["W_radier_principal"]
    sigma_medio = res["sigma_medio_kgfcm2"]
    caso2 = res["casos"][1]
    M2 = caso2["M_tf_m"]
    W_resistente = W * L ** 2 / 6.0

    x, y = np.meshgrid(np.linspace(-L/2, L/2, 40), np.linspace(-W/2, W/2, 40))
    sigma = sigma_medio + M2 * 1000.0 * y / (W_resistente * 10000.0)

    fig = go.Figure(data=[go.Surface(
        x=x, y=y, z=sigma, colorscale="YlOrRd", showscale=True,
        colorbar=dict(title="kgf/cm²"),
    )])
    fig.update_layout(
        scene=dict(
            xaxis_title="Comprimento (m)", yaxis_title="Largura (m)",
            zaxis_title="σ (kgf/cm²)",
        ),
        title="Distribuição de Tensões — Caso 2",
        height=450, margin=dict(l=10, r=10, t=40, b=10),
    )
    return fig


def plot_arranjo_estacas_plotly(res: dict):
    """Arranjo de estacas em planta."""
    L = res["L_radier_principal"]; W = res["W_radier_principal"]
    usar_estacas = res["usar_estacas"]
    n_linhas = res["n_linhas"]; n_colunas = res["n_colunas"]
    num_estacas = res["num_estacas"]

    fig = go.Figure()

    # Radier
    fig.add_shape(type="rect", x0=0, y0=0, x1=L, y1=W,
                  line=dict(color="black", width=2), fillcolor="rgba(21,101,192,0.1)")

    if usar_estacas and num_estacas > 0:
        esp_x = L / (n_linhas + 1)
        esp_y = W / (n_colunas + 1)
        x_est = np.linspace(esp_x, L - esp_x, n_linhas)
        y_est = np.linspace(esp_y, W - esp_y, n_colunas)
        X, Y = np.meshgrid(x_est, y_est)
        labels = [f"E{i+1}" for i in range(X.size)]

        fig.add_trace(go.Scatter(
            x=X.flatten(), y=Y.flatten(), mode="markers+text",
            marker=dict(size=14, color=BK_BLUE, symbol="circle"),
            text=labels, textposition="top center",
            name="Estacas",
        ))
        title = f"Arranjo — {num_estacas} estacas"
    else:
        title = "Fundação Direta — Sem Estacas"

    fig.update_layout(
        title=title, xaxis_title="Comprimento (m)", yaxis_title="Largura (m)",
        height=400, showlegend=False,
        xaxis=dict(scaleanchor="y", scaleratio=1),
    )
    return fig


# ===========================================================================
# RELATÓRIOS HTML
# ===========================================================================

def _html_header(titulo: str, meta: dict) -> str:
    data_str = datetime.now().strftime("%d/%m/%Y %H:%M")
    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>{titulo}</title>
<style>
body {{ font-family: Arial, Helvetica, sans-serif; margin: 24px; line-height: 1.6; color: #1a1a1a; }}
h1 {{ color: #1565C0; border-bottom: 3px solid #1565C0; padding-bottom: 6px; }}
h2 {{ color: #0D1B2A; margin-top: 24px; }}
table {{ border-collapse: collapse; width: 100%; margin-bottom: 16px; }}
table, th, td {{ border: 1px solid #ccc; }}
th {{ background: #f0f4f8; padding: 8px 10px; text-align: left; font-weight: 600; }}
td {{ padding: 6px 10px; text-align: left; }}
.ok {{ color: #43A047; font-weight: bold; }}
.nok {{ color: #E53935; font-weight: bold; }}
.header-box {{
    border: 1px solid #1565C0; padding: 16px; margin-bottom: 20px;
    background: linear-gradient(135deg, #f0f4f8 0%, #fff 100%);
    border-radius: 8px;
}}
.mat-table {{ background: #fafafa; }}
.mat-table th {{ background: #1565C0; color: white; }}
</style>
</head>
<body>
<div class="header-box">
    <h1>{titulo}</h1>
    <p><strong>Cliente:</strong> {meta.get("cliente","—")}</p>
    <p><strong>Projeto:</strong> {meta.get("projeto","—")}</p>
    <p><strong>Documento:</strong> {meta.get("documento","—")}</p>
    <p><strong>Referência:</strong> {meta.get("referencia","—")}</p>
    <p><strong>Data/Hora:</strong> {data_str}</p>
    <p><strong>Autor:</strong> BK Engenharia e Tecnologia</p>
</div>
"""


def _html_footer() -> str:
    return """
<hr>
<p style="text-align:center; color:#546E7A; font-size:12px;">
Relatório gerado automaticamente por BK Engenharia e Tecnologia — BK Fundações v2.0
</p>
</body></html>"""


def _html_status(ok: bool) -> str:
    return '<span class="ok">ATENDE</span>' if ok else '<span class="nok">NÃO ATENDE</span>'


def generate_html_report_tubulao(meta: dict, params: dict, res: dict) -> str:
    html = _html_header("Memória de Cálculo — Tubulão Curto", meta)
    lm = res["lista_materiais"]

    html += f"""
<h2>1. Dados de Entrada</h2>
<table>
<tr><th>Parâmetro</th><th>Valor</th><th>Unidade</th></tr>
<tr><td>SPT (NSPT)</td><td>{params["NSPT"]:.1f}</td><td>—</td></tr>
<tr><td>H1 / H2 / H3</td><td>{params["H1"]:.2f} / {params["H2"]:.2f} / {params["H3"]:.2f}</td><td>m</td></tr>
<tr><td>H total</td><td>{res["H"]:.2f}</td><td>m</td></tr>
<tr><td>Diâmetro D</td><td>{params["D"]:.2f}</td><td>m</td></tr>
<tr><td>fck</td><td>{params["fck"]:.0f}</td><td>MPa</td></tr>
<tr><td>Peso total (estrutura+equip)</td><td>{params["Peso_Total"]:.1f}</td><td>kgf</td></tr>
<tr><td>Velocidade do vento</td><td>{params["V_kmh"]:.0f}</td><td>km/h</td></tr>
<tr><td>S1 / S2 / S3</td><td>{params["S1"]:.2f} / {params["S2"]:.2f} / {params["S3"]:.2f}</td><td>—</td></tr>
</table>

<h2>2. Tensão Admissível</h2>
<p>σ_adm = NSPT / 5 = <strong>{res["oadm"]:.2f} kgf/cm²</strong></p>

<h2>3. Geometria e Pesos</h2>
<table>
<tr><td>Área da base</td><td>{res["Sfund"]:.4f} m²</td></tr>
<tr><td>Volume de concreto</td><td>{res["Volume_concreto"]:.4f} m³</td></tr>
<tr><td>Peso do concreto</td><td>{res["Peso_concreto"]:.1f} kgf</td></tr>
<tr><td>Rz (vertical)</td><td>{res["Rz_vertical"]:.1f} kgf</td></tr>
</table>

<h2>4. Verificações de Segurança</h2>
<table>
<tr><th>Verificação</th><th>Resultado</th><th>Status</th></tr>
<tr><td>Cisalhamento (τwd ≤ τc)</td><td>{res["twd"]:.4f} ≤ {res["tc"]:.4f} kgf/cm²</td><td>{_html_status(res["verif_cisalhamento_ok"])}</td></tr>
<tr><td>Grenoble (Psu)</td><td>Psu = {res["Psu"]:.1f} kgf</td><td>{_html_status(res["cond_grenoble_ok"])}</td></tr>
<tr><td>Sulzberger (FS ≥ 1,5)</td><td>FS = {res["FS_sulzberger"]:.2f}</td><td>{_html_status(res["cond_sulzberger_ok"])}</td></tr>
<tr><td>Cone de arrancamento</td><td>Ra = {res["Ra"]:.1f} kgf</td><td>{_html_status(res["cond_cone_ok"])}</td></tr>
<tr><td>Capacidade vertical (FS ≥ 1,0)</td><td>FS = {res["FS_vertical_solo"]:.2f}</td><td>{_html_status(res["FS_vertical_solo"] >= 1.0)}</td></tr>
</table>

<h2>5. Armaduras</h2>
<table>
<tr><td>N1 (longitudinais)</td><td>{res["num_barras_N1"]} barras Ø{res["bitola_N1_mm"]:.1f} mm — As = {res["As_total_N1_cm2"]:.2f} cm²</td></tr>
<tr><td>N2 (estribos)</td><td>{res["num_estribos"]} estribos Ø{res["bitola_N2_mm"]:.1f} mm — As = {res["As_N2_cm2"]:.2f} cm²/m</td></tr>
</table>

<h2>6. Lista de Materiais</h2>
<table class="mat-table">
<tr><th>Item</th><th>Descrição</th><th>Quantidade</th></tr>
<tr><td>Concreto fck={params["fck"]:.0f} MPa</td><td>Fuste tubulão</td><td>{lm["concreto_m3"]:.3f} m³</td></tr>
<tr><td>Brita (lastro 5 cm)</td><td>Base da fundação</td><td>{lm["brita_m3"]:.3f} m³</td></tr>
<tr><td>Escavação</td><td>Mecânica / manual</td><td>{lm["escavacao_m3"]:.3f} m³</td></tr>
<tr><td>Aço CA-50 (N1)</td><td>{lm["aco_N1_descricao"]}</td><td>{lm["aco_N1_kg"]:.2f} kg</td></tr>
<tr><td>Aço CA-60 (N2)</td><td>{lm["aco_N2_descricao"]}</td><td>{lm["aco_N2_kg"]:.2f} kg</td></tr>
<tr><td><strong>Aço total</strong></td><td>—</td><td><strong>{lm["aco_total_kg"]:.2f} kg</strong></td></tr>
<tr><td>Forma</td><td>Fuste + base</td><td>{lm["forma_m2"]:.2f} m²</td></tr>
</table>
"""
    html += _html_footer()
    return html


def generate_html_report_sapata(meta: dict, params: dict, res: dict) -> str:
    html = _html_header("Memória de Cálculo — Sapata Isolada", meta)
    lm = res["lista_materiais"]

    html += f"""
<h2>1. Dados de Entrada</h2>
<table>
<tr><th>Parâmetro</th><th>Valor</th><th>Unidade</th></tr>
<tr><td>SPT (NSPT)</td><td>{res["NSPT"]:.1f}</td><td>—</td></tr>
<tr><td>Sapata (Sx × Sy × Sz)</td><td>{res["Sx"]:.2f} × {res["Sy"]:.2f} × {res["Sz"]:.2f}</td><td>m</td></tr>
<tr><td>Pedestal (Px × Py × Pz)</td><td>{res["Px"]:.2f} × {res["Py"]:.2f} × {res["Pz"]:.2f}</td><td>m</td></tr>
<tr><td>fck</td><td>{params["fck"]:.0f}</td><td>MPa</td></tr>
<tr><td>Peso Estrutura+Equip</td><td>{res["Peso_Estrutura_Equip"]:.1f}</td><td>kgf</td></tr>
</table>

<h2>2. Tensão Admissível</h2>
<p>σ_adm = NSPT / 5 = <strong>{res["oadm"]:.2f} kgf/cm²</strong></p>

<h2>3. Verificações</h2>
<table>
<tr><th>Verificação</th><th>Resultado</th><th>Status</th></tr>
<tr><td>Excentricidade (e ≤ B/6)</td><td>e = {res["e"]:.3f} m ≤ {res["e_lim"]:.3f} m</td><td>{_html_status(res["excentricidade_ok"])}</td></tr>
<tr><td>σ_sup ≤ σ_adm</td><td>{res["sigma_sup_kgfcm2"]:.3f} ≤ {res["oadm"]:.2f} kgf/cm²</td><td>{_html_status(res["tensao_sup_ok"])}</td></tr>
<tr><td>σ_inf ≥ 0</td><td>{res["sigma_inf_kgfcm2"]:.3f} kgf/cm²</td><td>{_html_status(res["tensao_inf_ok"])}</td></tr>
<tr><td>Punção (v ≤ τRd)</td><td>{res["v"]:.3f} ≤ {res["trd"]:.3f} kgf/cm²</td><td>{_html_status(res["cisalhamento_ok"])}</td></tr>
<tr><td>Altura (Sz ≥ Hmin)</td><td>{res["Sz"]:.3f} ≥ {res["Hsapata"]:.3f} m</td><td>{_html_status(res["altura_ok"])}</td></tr>
<tr><td>FS vertical</td><td>{res["FS_vertical"]:.2f}</td><td>{_html_status(res["FS_vertical"] >= 1.0)}</td></tr>
</table>

<h2>4. Armaduras</h2>
<table>
<tr><td>As_x (necessária / mínima)</td><td>{res["As_x"]:.2f} / {res["As_min_x"]:.2f} cm²/m</td></tr>
<tr><td>As_y (necessária / mínima)</td><td>{res["As_y"]:.2f} / {res["As_min_y"]:.2f} cm²/m</td></tr>
</table>

<h2>5. Lista de Materiais</h2>
<table class="mat-table">
<tr><th>Item</th><th>Quantidade</th></tr>
<tr><td>Concreto fck={params["fck"]:.0f} MPa</td><td>{lm["concreto_m3"]:.3f} m³</td></tr>
<tr><td>Brita (lastro 5 cm)</td><td>{lm["brita_m3"]:.3f} m³</td></tr>
<tr><td>Escavação</td><td>{lm["escavacao_m3"]:.3f} m³</td></tr>
<tr><td>Aço — dir. X</td><td>{lm["aco_dir_x_cm2m"]:.2f} cm²/m</td></tr>
<tr><td>Aço — dir. Y</td><td>{lm["aco_dir_y_cm2m"]:.2f} cm²/m</td></tr>
<tr><td><strong>Aço total</strong></td><td><strong>{lm["aco_total_kg"]:.2f} kg</strong></td></tr>
<tr><td>Forma</td><td>{lm["forma_m2"]:.2f} m²</td></tr>
</table>
"""
    html += _html_footer()
    return html


def generate_html_report_sapata_corrida_dupla(meta: dict, params: dict, res: dict) -> str:
    html = _html_header("Memória de Cálculo — Sapata Corrida com 2 Pedestais", meta)
    lm = res["lista_materiais"]

    html += f"""
<h2>1. Dados de Entrada</h2>
<table>
<tr><th>Parâmetro</th><th>Valor</th><th>Unidade</th></tr>
<tr><td>SPT (NSPT)</td><td>{res["NSPT"]:.1f}</td><td>—</td></tr>
<tr><td>Sapata (Sx × Sy × Sz)</td><td>{res["Sx"]:.2f} × {res["Sy"]:.2f} × {res["Sz"]:.2f}</td><td>m</td></tr>
<tr><td>Pedestal (Px × Py × Pz)</td><td>{res["Px"]:.2f} × {res["Py"]:.2f} × {res["Pz"]:.2f}</td><td>m</td></tr>
<tr><td>Dist. eixo-eixo</td><td>{res["d_eixo_eixo"]:.2f}</td><td>m</td></tr>
<tr><td>fck</td><td>{res["fck"]:.0f}</td><td>MPa</td></tr>
<tr><td>Vento (V₀)</td><td>{res["V_kmh"]:.0f}</td><td>km/h</td></tr>
</table>

<h2>2. Volumes e Pesos</h2>
<table>
<tr><td>V_sapata</td><td>{res["V_sapata"]:.3f} m³</td></tr>
<tr><td>V_pedestais (2×)</td><td>{res["V_pedestais"]:.3f} m³</td></tr>
<tr><td>Peso total aplicado</td><td>{res["Peso_total_aplicado"]:.1f} kgf</td></tr>
</table>

<h2>3. Verificações</h2>
<table>
<tr><th>Verificação</th><th>Resultado</th><th>Status</th></tr>
<tr><td>Excentricidade (e ≤ Sx/6)</td><td>e = {res["e"]:.3f} ≤ {res["e_lim"]:.3f} m</td><td>{_html_status(res["excentricidade_ok"])}</td></tr>
<tr><td>σ_max ≤ σ_adm</td><td>{res["sigma_max"]:.1f} ≤ {res["sigma_adm"]:.1f} kgf/m²</td><td>{_html_status(res["tensao_max_ok"])}</td></tr>
<tr><td>σ_min ≥ 0</td><td>{res["sigma_min"]:.1f} kgf/m²</td><td>{_html_status(res["tensao_min_ok"])}</td></tr>
<tr><td>Cisalhamento (v ≤ τRd)</td><td>{res["v"]:.3f} ≤ {res["trd"]:.3f} kgf/cm²</td><td>{_html_status(res["cisalhamento_ok"])}</td></tr>
<tr><td>Altura (Sz ≥ Hmin)</td><td>{res["Sz"]:.3f} ≥ {res["Hmin"]:.3f} m</td><td>{_html_status(res["altura_ok"])}</td></tr>
</table>

<h2>4. Lista de Materiais</h2>
<table class="mat-table">
<tr><th>Item</th><th>Quantidade</th></tr>
<tr><td>Concreto fck={res["fck"]:.0f} MPa</td><td>{lm["concreto_m3"]:.3f} m³</td></tr>
<tr><td>Brita (lastro 5 cm)</td><td>{lm["brita_m3"]:.3f} m³</td></tr>
<tr><td>Escavação</td><td>{lm["escavacao_m3"]:.3f} m³</td></tr>
<tr><td>Aço — dir. X</td><td>{lm["aco_dir_x_cm2m"]:.2f} cm²/m</td></tr>
<tr><td>Aço — dir. Y</td><td>{lm["aco_dir_y_cm2m"]:.2f} cm²/m</td></tr>
<tr><td><strong>Aço total</strong></td><td><strong>{lm["aco_total_kg"]:.2f} kg</strong></td></tr>
<tr><td>Forma</td><td>{lm["forma_m2"]:.2f} m²</td></tr>
</table>
"""
    html += _html_footer()
    return html


def generate_html_report_base_trafo(meta: dict, params: dict, res: dict) -> str:
    html = _html_header("Memória de Cálculo — Base e Bacia de Transformador", meta)

    linhas_casos = ""
    for i, c in enumerate(res["casos"], start=1):
        status_cls = "ok" if c["status"] == "ATENDIDO" else "nok"
        linhas_casos += (
            f'<tr><td>{i}</td><td>{c["descricao"]}</td>'
            f'<td>{c["M_tf_m"]:.2f}</td><td>{c["sigma_max_kgfcm2"]:.3f}</td>'
            f'<td><span class="{status_cls}">{c["status"]}</span></td></tr>\n'
        )

    bacia_status = _html_status(res["bacia_atende"])

    html += f"""
<h2>1. Dados Gerais</h2>
<table>
<tr><td>Peso do transformador</td><td>{res["Peso_transformador_tf"]:.2f} tf</td></tr>
<tr><td>Volume de óleo</td><td>{res["Volume_oleo_litros"]:.0f} L</td></tr>
<tr><td>σ_adm (superfície)</td><td>{res["sigma_adm_superficie"]:.3f} kgf/cm²</td></tr>
</table>

<h2>2. Radier e Pedestais</h2>
<table>
<tr><td>Radier</td><td>{res["L_radier_principal"]:.2f} × {res["W_radier_principal"]:.2f} × {res["H_radier_principal"]:.2f} m</td></tr>
<tr><td>Pedestais (2×)</td><td>{res["L_pedestal"]:.2f} × {res["W_pedestal"]:.2f} × {res["H_pedestal"]:.2f} m</td></tr>
<tr><td>Volume total concreto</td><td>{res["Vol_total_concreto_m3"]:.2f} m³</td></tr>
<tr><td>Peso total</td><td>{res["Peso_total_tf"]:.2f} tf</td></tr>
<tr><td>σ médio</td><td>{res["sigma_medio_kgfcm2"]:.3f} kgf/cm²</td></tr>
</table>

<h2>3. Verificação de Tensões</h2>
<table>
<tr><th>Caso</th><th>Descrição</th><th>M (tf·m)</th><th>σ_max (kgf/cm²)</th><th>Status</th></tr>
{linhas_casos}
</table>

<h2>4. Fundação: {res["tipo_fundacao"]}</h2>
<table>
<tr><td>Número de estacas</td><td>{res["num_estacas"]}</td></tr>
<tr><td>FS estacas</td><td>{res["FS_estacas"]:.2f}</td></tr>
</table>

<h2>5. Bacia de Contenção (NBR 13231)</h2>
<table>
<tr><td>Volume útil (80%)</td><td>{res["Volume_util_bacia_m3"]:.2f} m³</td></tr>
<tr><td>Volume requerido (20% óleo)</td><td>{res["target_volume_m3"]:.2f} m³</td></tr>
<tr><td>Status</td><td>{bacia_status}</td></tr>
</table>

<h2>6. Aço Total</h2>
<table class="mat-table">
<tr><th>Componente</th><th>Peso (kg)</th></tr>
<tr><td>Radier</td><td>{res["peso_aco_radier_kg"]:.1f}</td></tr>
<tr><td>Pedestais</td><td>{res["peso_aco_pedestal_kg"]:.1f}</td></tr>
<tr><td>Estacas</td><td>{res["peso_total_aco_estacas_kg"]:.1f}</td></tr>
<tr><td>Blocos de coroamento</td><td>{res["Peso_total_aco_blocos_kg"]:.1f}</td></tr>
<tr><td><strong>TOTAL</strong></td><td><strong>{res["peso_total_aco_kg"]:.1f}</strong></td></tr>
</table>
"""
    html += _html_footer()
    return html


# ===========================================================================
# INTERFACE STREAMLIT — ABAS
# ===========================================================================

def _verif_badge(ok: bool, texto_ok: str, texto_nok: str):
    """Exibe badge de verificação colorido."""
    if ok:
        st.success(f"✅ {texto_ok}")
    else:
        st.error(f"❌ {texto_nok}")


def _lista_materiais_ui(lm: dict, titulo: str = "📦 Lista de Materiais"):
    """Renderiza a lista de materiais como tabela no Streamlit."""
    st.markdown(f"#### {titulo}")
    import pandas as pd
    rows = []
    for k, v in lm.items():
        if k.startswith("aco_N"):
            lbl = k.replace("aco_", "Aço ").replace("_descricao", " (descrição)").replace("_kg", " (kg)")
        elif k == "concreto_m3":
            lbl = "Concreto (m³)"
        elif k == "brita_m3":
            lbl = "Brita lastro (m³)"
        elif k == "escavacao_m3":
            lbl = "Escavação (m³)"
        elif k == "aco_total_kg":
            lbl = "⚙️ Aço total (kg)"
        elif k == "forma_m2":
            lbl = "Forma (m²)"
        elif "cm2m" in k:
            lbl = k.replace("aco_dir_", "Aço dir. ").replace("_cm2m", " (cm²/m)")
        else:
            lbl = k
        rows.append({"Item": lbl, "Valor": v})
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)


def aba_tubulao_curto():
    st.markdown('<div class="section-title">🔩 Fundação em Tubulão Curto</div>', unsafe_allow_html=True)

    with st.expander("📋 Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente", value="ENERGISA - ES", key="tub_cliente")
            projeto = st.text_input("Projeto", value="Subestação LAGARTOS II", key="tub_proj")
        with col2:
            documento = st.text_input("Documento", value="MC Fundação TP e TC 69kV", key="tub_doc")
            referencia = st.text_input("Referência", value="ESE-2LAG-209-047 - Rel. Sondagem", key="tub_ref")

    st.markdown("---")

    with st.form("form_tubulao"):
        col1, col2, col3 = st.columns(3)

        with col1:
            st.markdown("**Solo e Geometria**")
            NSPT = st.number_input("SPT (NSPT)", value=6.0, min_value=1.0)
            H1 = st.number_input("H1 (m)", value=1.0)
            H2 = st.number_input("H2 (m)", value=1.0)
            H3 = st.number_input("H3 (m)", value=0.0)
            D = st.number_input("Diâmetro D (m)", value=0.8, min_value=0.2)
            N_bases = st.number_input("Nº de bases", value=1, min_value=1)
            H_total = st.number_input("Altura total estrutura+equip (m)", value=3.21)
            H_equip = st.number_input("Altura do equipamento (m)", value=0.0)
            L_est_equip = st.number_input("Largura proj. ao vento (m)", value=0.2)

        with col2:
            st.markdown("**Concreto e Cargas**")
            fck = st.number_input("fck (MPa)", value=25.0)
            cobrimento_arm_cm = st.number_input("Cobrimento (cm)", value=4.0)
            Peso_Total = st.number_input("Peso total (kgf)", value=356.0)
            V_kmh = st.number_input("Vel. vento V₀ (km/h)", value=150.0)
            S1 = st.number_input("S1 (topografia)", value=1.0)
            S2 = st.number_input("S2 (rugosidade)", value=0.88)
            S3 = st.number_input("S3 (estatístico)", value=1.1)
            Tcabo = st.number_input("Tração por cabo (kgf)", value=0.0)
            Ncabos = st.number_input("Nº de cabos", value=0, min_value=0)
            Angulo_tracao_graus = st.number_input("Ângulo tração (°)", value=0.0)

        with col3:
            st.markdown("**Solo e Armadura**")
            H_tracionamento = st.number_input("Altura tracionamento (m)", value=0.0)
            F_ext = st.number_input("F_ext horizontal (kgf)", value=0.0)
            Solo = st.number_input("γ_nat solo (kgf/m³)", value=1850.0)
            y_agua = st.number_input("γ_água (kgf/m³)", value=800.0)
            c_solo = st.number_input("Coesão c (kgf/m²)", value=5000.0)
            ang_atrito = st.number_input("Ângulo atrito φ (°)", value=15.0)
            bitola_N1_mm = st.number_input("Bitola N1 (mm)", value=12.5)
            bitola_N2_mm = st.number_input("Bitola N2 (mm)", value=6.3)
            espac_N1_m = st.number_input("Espaç. N1 (m)", value=0.20)
            espac_N2_m = st.number_input("Espaç. N2 (m)", value=0.15)
            gamma_conc = st.number_input("γ_concreto (kgf/m³)", value=2500.0)

        fa_grenoble = st.selectbox("Fator fa (Grenoble)", options=[0.7, 0.9], index=1,
                                   help="0,7 areia / 0,9 argila")
        submitted = st.form_submit_button("⚡ Calcular Tubulão", type="primary")

    if not submitted:
        st.info("Preencha os dados e clique em **Calcular Tubulão**.")
        return

    params = dict(
        NSPT=NSPT, H1=H1, H2=H2, H3=H3, D=D, N_bases=N_bases,
        H_total=H_total, H_equip=H_equip, L_est_equip=L_est_equip,
        fck=fck, cobrimento_arm_cm=cobrimento_arm_cm, Peso_Total=Peso_Total,
        V_kmh=V_kmh, S1=S1, S2=S2, S3=S3,
        Tcabo=Tcabo, Ncabos=Ncabos, Angulo_tracao_graus=Angulo_tracao_graus,
        H_tracionamento=H_tracionamento, F_ext=F_ext,
        Solo=Solo, y_agua=y_agua, c_solo=c_solo, ang_atrito=ang_atrito,
        bitola_N1_mm=bitola_N1_mm, bitola_N2_mm=bitola_N2_mm,
        espac_N1_m=espac_N1_m, espac_N2_m=espac_N2_m,
        fa_grenoble=fa_grenoble, gamma_conc=gamma_conc,
    )
    meta = dict(cliente=cliente, projeto=projeto, documento=documento, referencia=referencia)
    res = calcula_tubulao_curto(params)

    # ── Resultados ──
    st.markdown("### 📊 Resultados Principais")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("σ_adm", f"{res['oadm']:.2f} kgf/cm²")
        st.metric("Volume concreto", f"{res['Volume_concreto']:.3f} m³")
        st.metric("Peso concreto", f"{res['Peso_concreto']:.0f} kgf")
    with c2:
        st.metric("fcd", f"{res['fcd']:.1f} kgf/cm²")
        st.metric("Mz", f"{res['M_z']:.1f} kgf·m")
        st.metric("M_max (Grenoble)", f"{res['M_max']:.1f} kgf·m")
    with c3:
        st.metric("FS Sulzberger", f"{res['FS_sulzberger']:.2f}")
        st.metric("FS vertical", f"{res['FS_vertical_solo']:.2f}")
        st.metric("Psu (Grenoble)", f"{res['Psu']:.0f} kgf")

    st.markdown("---")
    st.markdown("#### ✅ Verificações de Segurança")
    v1, v2 = st.columns(2)
    with v1:
        _verif_badge(res["verif_cisalhamento_ok"], "Cisalhamento ATENDIDO", "Cisalhamento NÃO ATENDIDO")
        _verif_badge(res["cond_grenoble_ok"], "Grenoble ATENDIDO", "Grenoble NÃO ATENDIDO")
        _verif_badge(res["FS_vertical_solo"] >= 1.0,
                     f"FS vertical = {res['FS_vertical_solo']:.2f}",
                     f"FS vertical = {res['FS_vertical_solo']:.2f} < 1,0")
    with v2:
        _verif_badge(res["cond_sulzberger_ok"], "Sulzberger ATENDIDO (FS≥1,5)", "Sulzberger NÃO ATENDIDO")
        _verif_badge(res["cond_cone_ok"], "Cone arrancamento ATENDIDO", "Cone arrancamento NÃO ATENDIDO")

    st.markdown("---")
    _lista_materiais_ui(res["lista_materiais"])

    st.markdown("---")
    st.markdown("### 📈 Visualizações")
    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(plot_tubulao_3d_plotly(D, res["H"]), use_container_width=True)
    with g2:
        st.plotly_chart(plot_tensoes_3d_plotly(res["oadm"], D), use_container_width=True)

    st.markdown("---")
    html_report = generate_html_report_tubulao(meta, params, res)
    st.download_button("📥 Baixar Relatório HTML", data=html_report.encode("utf-8"),
                       file_name="relatorio_tubulao.html", mime="text/html")

    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} por BK Engenharia e Tecnologia.")


def aba_sapata_radier():
    st.markdown('<div class="section-title">🧱 Sapata Isolada / Radier</div>', unsafe_allow_html=True)

    with st.expander("📋 Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente", value="ENERGISA - ES", key="sap_cliente")
            projeto = st.text_input("Projeto", value="Subestação LAGARTOS II", key="sap_proj")
        with col2:
            documento = st.text_input("Documento", value="MC Fundação DJ 13,8kV", key="sap_doc")
            referencia = st.text_input("Referência", value="ESE-2LAG-209-047 - Rel. Sondagem", key="sap_ref")

    st.markdown("---")
    with st.form("form_sapata"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Geometria**")
            Px = st.number_input("Px pedestal (m)", value=2.0)
            Py = st.number_input("Py pedestal (m)", value=2.0)
            Pz = st.number_input("Pz altura pedestal (m)", value=0.2)
            Sx = st.number_input("Sx sapata (m)", value=2.0)
            Sy = st.number_input("Sy sapata (m)", value=2.0)
            Sz = st.number_input("Sz altura sapata (m)", value=0.2)
            NSPT = st.number_input("SPT (NSPT)", value=6.0, min_value=1.0)
        with col2:
            st.markdown("**Cargas e Vento**")
            H_total = st.number_input("Altura estrutura+equip (m)", value=1.94)
            L_est_equip = st.number_input("Largura proj. vento (m)", value=0.5)
            V_kmh = st.number_input("Vel. vento V₀ (km/h)", value=150.0)
            S1 = st.number_input("S1", value=1.0)
            S2 = st.number_input("S2", value=0.88)
            S3 = st.number_input("S3", value=1.1)
            H_tracionamento = st.number_input("H tracionamento (m)", value=0.0)
            Tcabo = st.number_input("Tração cabos (kgf)", value=0.0)
            Ncabos = st.number_input("Nº cabos", value=0, min_value=0)
            Angulo_tracao = st.number_input("Ângulo cabos (°)", value=0.0)
        with col3:
            st.markdown("**Materiais**")
            F_ext = st.number_input("F_ext horiz. (kgf)", value=0.0)
            fck = st.number_input("fck (MPa)", value=25.0)
            cobrimento_cm = st.number_input("Cobrimento (cm)", value=4.0)
            Peso_Estrutura_Equip = st.number_input("Peso Estr.+Equip (kgf)", value=856.0)
            gamma_conc = st.number_input("γ_concreto (kgf/m³)", value=2500.0)
            Solo = st.number_input("γ_nat solo (kgf/m³)", value=1850.0)
            y_agua = st.number_input("γ_água (kgf/m³)", value=800.0)
        submitted = st.form_submit_button("⚡ Calcular Sapata", type="primary")

    if not submitted:
        st.info("Preencha os dados e clique em **Calcular Sapata**.")
        return

    params = dict(
        Px=Px, Py=Py, Pz=Pz, Sx=Sx, Sy=Sy, Sz=Sz, NSPT=NSPT,
        H_total=H_total, L_est_equip=L_est_equip, V_kmh=V_kmh,
        S1=S1, S2=S2, S3=S3, H_tracionamento=H_tracionamento,
        Tcabo=Tcabo, Ncabos=Ncabos, Angulo_tracao=Angulo_tracao,
        F_ext=F_ext, fck=fck, cobrimento_cm=cobrimento_cm,
        Peso_Estrutura_Equip=Peso_Estrutura_Equip, gamma_conc=gamma_conc,
        Solo=Solo, y_agua=y_agua,
    )
    meta = dict(cliente=cliente, projeto=projeto, documento=documento, referencia=referencia)
    res = calcula_sapata(params)

    st.markdown("### 📊 Resultados Principais")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("σ_adm", f"{res['oadm']:.2f} kgf/cm²")
        st.metric("Área base", f"{res['Abase']:.3f} m²")
        st.metric("Volume concreto", f"{res['Volume_concreto']:.3f} m³")
    with c2:
        st.metric("Peso concreto", f"{res['Peso_concreto']:.0f} kgf")
        st.metric("Peso total", f"{res['Peso_Total']:.0f} kgf")
        st.metric("FS vertical", f"{res['FS_vertical']:.2f}")
    with c3:
        st.metric("σ_sup", f"{res['sigma_sup_kgfcm2']:.3f} kgf/cm²")
        st.metric("σ_inf", f"{res['sigma_inf_kgfcm2']:.3f} kgf/cm²")
        st.metric("Excentricidade", f"{res['e']:.3f} m")

    st.markdown("---")
    st.markdown("#### ✅ Verificações")
    v1, v2 = st.columns(2)
    with v1:
        _verif_badge(res["excentricidade_ok"], "Excentricidade ATENDIDA", "Excentricidade NÃO ATENDIDA")
        _verif_badge(res["tensao_sup_ok"], "σ_sup ≤ σ_adm", "σ_sup > σ_adm")
        _verif_badge(res["tensao_inf_ok"], "σ_inf ≥ 0", "σ_inf < 0 (tração)")
    with v2:
        _verif_badge(res["cisalhamento_ok"], f"Punção: v={res['v']:.3f} ≤ τRd={res['trd']:.3f}", "Punção NÃO ATENDIDA")
        _verif_badge(res["altura_ok"], f"Altura: Sz={res['Sz']:.3f} ≥ Hmin={res['Hsapata']:.3f}", "Altura insuficiente")
        _verif_badge(res["FS_vertical"] >= 1.0, f"FS vertical = {res['FS_vertical']:.2f}", "FS vertical < 1,0")

    st.markdown("---")
    _lista_materiais_ui(res["lista_materiais"])

    st.markdown("---")
    st.markdown("### 📈 Visualizações")
    st.plotly_chart(plot_sapata_tensoes_plotly(res), use_container_width=True)

    st.markdown("---")
    html_report = generate_html_report_sapata(meta, params, res)
    st.download_button("📥 Baixar Relatório HTML", data=html_report.encode("utf-8"),
                       file_name="relatorio_sapata.html", mime="text/html")
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} por BK Engenharia e Tecnologia.")


def aba_sapata_corrida_dupla():
    st.markdown('<div class="section-title">🏗️ Sapata Corrida com 2 Pedestais</div>', unsafe_allow_html=True)

    with st.expander("📋 Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente", value="ENERGISA - ES", key="sc_cliente")
            projeto = st.text_input("Projeto", value="SE PAC / SE SEN / SE AAL / SE EPT", key="sc_proj")
        with col2:
            documento = st.text_input("Documento", value="MC Sapata Corrida 2 Pedestais", key="sc_doc")
            referencia = st.text_input("Referência", value="Rel. Sondagem / NBR 6122 / NBR 6118", key="sc_ref")

    st.markdown("---")
    with st.form("form_sapata_corrida_dupla"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Geometria**")
            Sx = st.number_input("Sx sapata (m)", value=1.60)
            Sy = st.number_input("Sy sapata (m)", value=1.60)
            Sz = st.number_input("Sz sapata (m)", value=0.50)
            Px = st.number_input("Px pedestal (m)", value=0.30)
            Py = st.number_input("Py pedestal (m)", value=1.30)
            Pz = st.number_input("Pz pedestal (m)", value=0.70)
            d_eixo_eixo = st.number_input("Dist. eixo-eixo (m)", value=0.80)
        with col2:
            st.markdown("**Solo e Material**")
            NSPT = st.number_input("SPT (NSPT)", value=4.0, min_value=1.0)
            fck = st.number_input("fck (MPa)", value=25.0)
            cobrimento_cm = st.number_input("Cobrimento (cm)", value=4.0)
            gamma_conc = st.number_input("γ_concreto (kgf/m³)", value=2500.0)
            H_estrutura = st.number_input("Altura estrutura (m)", value=1.85)
            A_vento = st.number_input("Área proj. vento (m²)", value=0.80)
            Peso_equip = st.number_input("Peso estr.+equip (kgf)", value=430.0)
        with col3:
            st.markdown("**Vento (NBR 6123)**")
            V_kmh = st.number_input("Vel. vento V₀ (km/h)", value=150.0)
            S1 = st.number_input("S1", value=1.0)
            S2 = st.number_input("S2", value=0.88)
            S3 = st.number_input("S3", value=1.1)
            Nbases = st.number_input("Nº bases por equip.", value=1, min_value=1)
        submitted = st.form_submit_button("⚡ Calcular Sapata Corrida", type="primary")

    if not submitted:
        st.info("Preencha os dados e clique em **Calcular Sapata Corrida**.")
        return

    params = dict(
        Sx=Sx, Sy=Sy, Sz=Sz, Px=Px, Py=Py, Pz=Pz,
        d_eixo_eixo=d_eixo_eixo, NSPT=NSPT, fck=fck,
        cobrimento_cm=cobrimento_cm, gamma_conc=gamma_conc,
        H_estrutura=H_estrutura, A_vento=A_vento,
        V_kmh=V_kmh, S1=S1, S2=S2, S3=S3, Nbases=Nbases, Peso_equip=Peso_equip,
    )
    meta = dict(cliente=cliente, projeto=projeto, documento=documento, referencia=referencia)
    res = calcula_sapata_corrida_duplo(params)

    st.markdown("### 📊 Resultados Principais")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Volume total concreto", f"{res['V_total']:.3f} m³")
        st.metric("Peso total concreto", f"{res['peso_total_concreto']:.0f} kgf")
        st.metric("Peso total aplicado", f"{res['Peso_total_aplicado']:.0f} kgf")
    with c2:
        st.metric("σ_adm solo", f"{res['oadm']:.2f} kgf/cm²")
        st.metric("σ_max", f"{res['sigma_max']:.0f} kgf/m²")
        st.metric("σ_min", f"{res['sigma_min']:.0f} kgf/m²")
    with c3:
        st.metric("Excentricidade e", f"{res['e']:.3f} m")
        st.metric("Limite e_lim", f"{res['e_lim']:.3f} m")
        st.metric("Mvento", f"{res['Mvento']:.1f} kgf·m")

    st.markdown("---")
    st.markdown("#### ✅ Verificações")
    v1, v2 = st.columns(2)
    with v1:
        _verif_badge(res["excentricidade_ok"], "Excentricidade ATENDIDA", "Excentricidade NÃO ATENDIDA")
        _verif_badge(res["tensao_max_ok"], "σ_max ≤ σ_adm", "σ_max > σ_adm")
        _verif_badge(res["tensao_min_ok"], "σ_min ≥ 0", "σ_min < 0 (tração)")
    with v2:
        _verif_badge(res["cisalhamento_ok"], f"Cisalhamento v={res['v']:.3f} ≤ τRd={res['trd']:.3f}", "Cisalhamento NÃO ATENDIDO")
        _verif_badge(res["altura_ok"], f"Sz={res['Sz']:.3f} ≥ Hmin={res['Hmin']:.3f}", "Altura insuficiente")

    st.markdown("---")
    _lista_materiais_ui(res["lista_materiais"])

    st.markdown("---")
    st.markdown("### 📈 Distribuição de Tensões")
    st.plotly_chart(plot_tensoes_sapata_corrida_plotly(res), use_container_width=True)

    st.markdown("---")
    html_report = generate_html_report_sapata_corrida_dupla(meta, params, res)
    st.download_button("📥 Baixar Relatório HTML", data=html_report.encode("utf-8"),
                       file_name="relatorio_sapata_corrida.html", mime="text/html")
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} por BK Engenharia e Tecnologia.")


def aba_base_bacia_trafo():
    st.markdown('<div class="section-title">⚡ Base / Bacia de Transformador</div>', unsafe_allow_html=True)

    with st.expander("📋 Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente", value="ENERGISA - ES", key="trafo_cliente")
            projeto = st.text_input("Projeto", value="Subestação LAGARTOS II", key="trafo_proj")
        with col2:
            documento = st.text_input("Documento", value="MC Base e Bacia Transformador", key="trafo_doc")
            referencia = st.text_input("Referência", value="Rel. Geotécnico / NBR 13231", key="trafo_ref")

    st.markdown("---")
    with st.form("form_base_trafo"):
        col1, col2, col3 = st.columns(3)
        with col1:
            st.markdown("**Transformador e Solo**")
            Peso_transformador_tf = st.number_input("Peso trafo (tf)", value=60.0)
            Volume_oleo_litros = st.number_input("Volume óleo (L)", value=30000.0)
            sigma_adm_superficie = st.number_input("σ_adm superfície (kgf/cm²)", value=0.30)
            sigma_adm_profundidade = st.number_input("σ_adm profundidade (kgf/cm²)", value=0.40)
            profundidade_escavacao = st.number_input("Prof. escavação (m)", value=2.0)
        with col2:
            st.markdown("**Radier e Materiais**")
            Densidade_brita_tf_m3 = st.number_input("Dens. brita (tf/m³)", value=1.7)
            densidade_concreto_tf_m3 = st.number_input("Dens. concreto (tf/m³)", value=2.5)
            L_radier_principal = st.number_input("Comprimento radier (m)", value=6.0)
            W_radier_principal = st.number_input("Largura radier (m)", value=4.0)
            H_radier_principal = st.number_input("Altura radier (m)", value=0.60)
        with col3:
            st.markdown("**Pedestais e Estacas**")
            L_pedestal = st.number_input("C pedestal (m)", value=2.0)
            W_pedestal = st.number_input("L pedestal (m)", value=1.5)
            H_pedestal = st.number_input("H pedestal (m)", value=1.2)
            espacamento_entre_pedestais = st.number_input("Espaçamento pedestais (m)", value=1.0)
            diametro_estaca = st.number_input("Ø estaca (m)", value=0.4)
            profundidade_estaca = st.number_input("Prof. estaca (m)", value=12.0)
            usar_blocos = st.checkbox("Usar blocos de coroamento", value=True)

        st.markdown("---")
        st.markdown("**Bacia de Contenção**")
        cb1, cb2, cb3 = st.columns(3)
        with cb1:
            Comprimento_bacia = st.number_input("C bacia (m)", value=8.0)
        with cb2:
            Largura_bacia = st.number_input("L bacia (m)", value=6.0)
        with cb3:
            Altura_bacia = st.number_input("H bacia (m)", value=1.2)

        submitted = st.form_submit_button("⚡ Calcular Base / Bacia", type="primary")

    if not submitted:
        st.info("Preencha e clique em **Calcular Base / Bacia**.")
        return

    params = dict(
        Peso_transformador_tf=Peso_transformador_tf, Volume_oleo_litros=Volume_oleo_litros,
        sigma_adm_superficie=sigma_adm_superficie, sigma_adm_profundidade=sigma_adm_profundidade,
        profundidade_escavacao=profundidade_escavacao,
        Densidade_brita_tf_m3=Densidade_brita_tf_m3, densidade_concreto_tf_m3=densidade_concreto_tf_m3,
        L_radier_principal=L_radier_principal, W_radier_principal=W_radier_principal,
        H_radier_principal=H_radier_principal,
        L_pedestal=L_pedestal, W_pedestal=W_pedestal, H_pedestal=H_pedestal,
        espacamento_entre_pedestais=espacamento_entre_pedestais,
        Comprimento_bacia=Comprimento_bacia, Largura_bacia=Largura_bacia, Altura_bacia=Altura_bacia,
        diametro_estaca=diametro_estaca, profundidade_estaca=profundidade_estaca, usar_blocos=usar_blocos,
    )
    meta = dict(cliente=cliente, projeto=projeto, documento=documento, referencia=referencia)
    res = calcula_base_bacia_trafo(params)

    st.markdown("### 📊 Resultados")
    c1, c2, c3 = st.columns(3)
    with c1:
        st.metric("Área radier", f"{res['Area_radier_principal_m2']:.2f} m²")
        st.metric("Vol. concreto", f"{res['Vol_total_concreto_m3']:.2f} m³")
        st.metric("Peso fundação", f"{res['Peso_total_fundacao_tf']:.2f} tf")
    with c2:
        st.metric("Peso brita", f"{res['Peso_brita_tf']:.2f} tf")
        st.metric("Peso total", f"{res['Peso_total_tf']:.2f} tf")
        st.metric("σ_médio", f"{res['sigma_medio_kgfcm2']:.3f} kgf/cm²")
    with c3:
        st.metric("σ_max pior caso", f"{res['sigma_max_pior_kgfcm2']:.3f} kgf/cm²")
        st.metric("Tipo fundação", res["tipo_fundacao"])
        st.metric("Nº estacas", f"{res['num_estacas']}")

    st.markdown("---")
    st.markdown("#### Casos de carregamento")
    for i, c in enumerate(res["casos"], start=1):
        _verif_badge(
            c["status"] == "ATENDIDO",
            f"Caso {i}: σ_max={c['sigma_max_kgfcm2']:.3f} kgf/cm² — {c['descricao']}",
            f"Caso {i}: σ_max={c['sigma_max_kgfcm2']:.3f} kgf/cm² EXCEDIDO — {c['descricao']}"
        )

    if res["usar_estacas"] and res["num_estacas"] > 0:
        st.markdown("---")
        st.markdown("#### 🔩 Estacas")
        e1, e2 = st.columns(2)
        with e1:
            st.metric("Capacidade/estaca", f"{res['capacidade_estaca_kgf']:.0f} kgf")
            st.metric("Carga/estaca", f"{res['carga_por_estaca_kgf']:.0f} kgf")
        with e2:
            st.metric("FS estacas", f"{res['FS_estacas']:.2f}")
            st.metric("Aço estacas", f"{res['peso_total_aco_estacas_kg']:.1f} kg")

    st.markdown("---")
    st.markdown("#### 🛢️ Bacia de Contenção (NBR 13231)")
    _verif_badge(
        res["bacia_atende"],
        f"ATENDE: V_útil={res['Volume_util_bacia_m3']:.2f} m³ ≥ V_req={res['target_volume_m3']:.2f} m³",
        f"NÃO ATENDE: V_útil={res['Volume_util_bacia_m3']:.2f} m³ < V_req={res['target_volume_m3']:.2f} m³"
    )

    st.markdown("---")
    st.markdown("### 📈 Visualizações")
    g1, g2 = st.columns(2)
    with g1:
        st.plotly_chart(plot_tensoes_radier_trafo_plotly(res), use_container_width=True)
    with g2:
        st.plotly_chart(plot_arranjo_estacas_plotly(res), use_container_width=True)

    st.markdown("---")
    html_report = generate_html_report_base_trafo(meta, params, res)
    st.download_button("📥 Baixar Relatório HTML", data=html_report.encode("utf-8"),
                       file_name="relatorio_base_bacia_trafo.html", mime="text/html")
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} por BK Engenharia e Tecnologia.")


# ===========================================================================
# MAIN — NAVEGAÇÃO POR ABAS COM ÍCONES
# ===========================================================================

def main():
    st.set_page_config(
        page_title="BK Fundações",
        page_icon="🏗️",
        layout="wide",
    )

    # CSS global
    st.markdown(BK_CSS, unsafe_allow_html=True)

    # Header
    st.markdown(
        '<h1 style="color:#1565C0; margin-bottom:4px;">'
        '🏗️ BK Fundações — Cálculo de Fundações para Subestações</h1>',
        unsafe_allow_html=True,
    )
    st.caption("BK Engenharia e Tecnologia — v2.0")

    # ── Navegação por abas com ícones ──
    tabs = st.tabs([
        "🔩 Tubulão Curto",
        "🧱 Sapata / Radier",
        "🏗️ Sapata Corrida 2 Ped.",
        "⚡ Base / Bacia Trafo",
    ])

    with tabs[0]:
        aba_tubulao_curto()

    with tabs[1]:
        aba_sapata_radier()

    with tabs[2]:
        aba_sapata_corrida_dupla()

    with tabs[3]:
        aba_base_bacia_trafo()

    # Footer
    st.markdown("<div style='height:16px'></div>", unsafe_allow_html=True)
    st.markdown(
        "<footer>Produzido por BK Engenharia e Tecnologia — "
        f"{datetime.now().year}</footer>",
        unsafe_allow_html=True,
    )


if __name__ == "__main__":
    main()
