#!/usr/bin/env python3
# -*- coding: utf-8 -*-

"""
Aplicativo de Cálculo de Fundações

Autor: Márcio Knopp (BK Engenharia e Tecnologia)

Versão: Tubulão Curto + Sapata + Sapata Corrida/Radier + Base Trafo

Framework: Streamlit (interface web em arquivo único)

Para executar:

    pip install streamlit numpy matplotlib
    streamlit run fundacoes_app.py
"""

import math
import numpy as np
from datetime import datetime

import streamlit as st
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D  # noqa: F401 (necessário para projeção 3D)
from mpl_toolkits.mplot3d.art3d import Poly3DCollection


# ======================================================================================
# FUNÇÕES DE CÁLCULO - TUBULÃO CURTO
# ======================================================================================

def calcula_tubulao_curto(params: dict) -> dict:
    """
    Cálculo de tubulão curto, seguindo a lógica do script MATLAB
    com unidades em m, cm, kgf.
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

    # 3.2 – Tensão admissível do solo (kgf/cm²)
    oadm = NSPT / 5.0

    # 3.3 – Geometria
    H = H1 + H2 + H3
    Sfund = math.pi * (D / 2) ** 2
    Pfund = 2 * math.pi * (D / 2)
    Volume_concreto = Sfund * H

    Hestrutura = H_total - H_equip
    A_proj = H_total * L_est_equip

    # Peso próprio do concreto
    Peso_concreto = Volume_concreto * gamma_conc

    # 3.4 – Concreto
    fcd = (fck * 10.1972) / 1.4  # kgf/cm²
    fct = 0.3 * (fck ** (2 / 3) * 10)  # kgf/cm² (apenas referência)

    twd = (Peso_Total * 1.1) / (math.pi * D * H * 10000)  # kgf/cm²

    tc = 0.7 * 0.3 * (fck ** (2 / 3))
    tc = (tc / 1.4) * 0.85 * 10  # kgf/cm²

    verif_cisalhamento_ok = twd <= tc

    # Solo efetivo
    y_nat = Solo
    ys = y_nat - y_agua

    # 4 – Ações: vento e tração
    H_vento = H_total / 2.0
    V_ms = V_kmh * (1000 / 3600.0)
    vk = V_ms * S1 * S2 * S3
    q = 0.613 * (vk ** 2)  # N/m²

    F_xvento = (q * A_proj / N_bases) * 0.101972  # N→kgf
    Mvento = (H_vento * F_xvento) / 2.0

    Tcabos_total = (Tcabo * Ncabos) / N_bases if N_bases != 0 else 0.0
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

    # 5.2 – k do solo
    ang_atrito_rad = math.radians(ang_atrito)
    Kp = (1 + math.sin(ang_atrito_rad)) / (1 - math.sin(ang_atrito_rad))
    k = (Kp * ys + 2 * c_solo * math.sqrt(Kp)) / D

    E = 2.5e6
    I = (math.pi / 64.0) * (D ** 4)

    M_max = (k * (H ** 4)) / (8 * E * I) + M_z

    Psu = (fa_grenoble / 10000.0) * math.pi * ((D / 2.0) ** 2) * c_solo + (
        k * H * math.pi * ((D / 2.0) ** 2)
    )

    cond_grenoble_ok = (Tcabos_total + F_x) < Psu

    # 5.3 – Sulzberger
    D_cm = D * 100.0
    Rd_vertical = oadm * math.pi * (D_cm ** 2) / 4.0
    denom_sulz = (Tcabos_total + F_xvento)
    FS_sulzberger = 10000 * Rd_vertical / denom_sulz if denom_sulz != 0 else float("inf")
    cond_sulzberger_ok = FS_sulzberger >= 1.5

    # 5.4 – Cone (arrancamento)
    V_solo = math.pi * (D / 2.0) ** 2 * H
    A_c = math.pi * (D ** 2) / 4.0
    Ra = ys * V_solo + c_solo * A_c
    cond_cone_ok = Ra > (Tcabos_total + F_x)

    # Reações verticais
    Rz_vertical = Peso_Total + Peso_concreto
    cap_vertical = oadm * Sfund * 10000.0 * 3.65 # ESSE 3,65 É PARA RETIRAR
    FS_vertical_solo = cap_vertical / Rz_vertical if Rz_vertical != 0 else float("inf")

    # Insumos
    brita = Sfund * 0.05
    escavacao = Volume_concreto + brita

    # Armaduras
    cobrimento_m = cobrimento_arm_cm / 100.0
    D_efetivo = D - 2 * cobrimento_m
    H_efetivo = H - 2 * cobrimento_m

    bitola_N1_cm = bitola_N1_mm / 10.0
    bitola_N2_cm = bitola_N2_mm / 10.0

    area_barra_N1_cm2 = math.pi * (bitola_N1_cm ** 2) / 4.0
    area_barra_N2_cm2 = math.pi * (bitola_N2_cm ** 2) / 4.0

    fyd = 500.0 / 1.15  # kgf/cm²

    M_solicitado_kgf_cm = M_z * 100.0
    d_cm = H_efetivo * 100.0
    z_cm = 0.9 * d_cm if d_cm > 0 else 0.0

    As_N1_cm2 = M_solicitado_kgf_cm / (fyd * z_cm) if (fyd * z_cm) != 0 else 0.0

    circ_efetiva = math.pi * D_efetivo
    num_barras_N1 = max(3, int(circ_efetiva / espac_N1_m)) if espac_N1_m > 0 else 3
    As_total_N1_cm2 = num_barras_N1 * area_barra_N1_cm2

    num_estribos = max(2, int(H_efetivo / espac_N2_m)) if espac_N2_m > 0 else 2
    comprimento_estribo = math.pi * D_efetivo
    area_total_N2_cm2 = (
        num_estribos * comprimento_estribo * area_barra_N2_cm2 / H_efetivo
        if H_efetivo > 0
        else 0.0
    )
    As_N2_cm2 = area_total_N2_cm2

    comprimento_N1_m = H_efetivo + 0.10
    comprimento_N2_m = comprimento_estribo + 0.30

    resultados = {
        "oadm": oadm,
        "H": H,
        "Sfund": Sfund,
        "Pfund": Pfund,
        "Volume_concreto": Volume_concreto,
        "Hestrutura": Hestrutura,
        "A_proj": A_proj,
        "fcd": fcd,
        "fct": fct,
        "twd": twd,
        "tc": tc,
        "verif_cisalhamento_ok": verif_cisalhamento_ok,
        "H_vento": H_vento,
        "V_ms": V_ms,
        "vk": vk,
        "q": q,
        "F_xvento": F_xvento,
        "Mvento": Mvento,
        "Tcabos_total": Tcabos_total,
        "TcabosX": TcabosX,
        "TcabosY": TcabosY,
        "McabosX": McabosX,
        "McabosY": McabosY,
        "Mfext": Mfext,
        "Mtotal_x": Mtotal_x,
        "Mtotal_y": Mtotal_y,
        "F_x": F_x,
        "F_y": F_y,
        "M_z": M_z,
        "ys": ys,
        "Kp": Kp,
        "k": k,
        "E": E,
        "I": I,
        "M_max": M_max,
        "Psu": Psu,
        "cond_grenoble_ok": cond_grenoble_ok,
        "FS_sulzberger": FS_sulzberger,
        "cond_sulzberger_ok": cond_sulzberger_ok,
        "Ra": Ra,
        "cond_cone_ok": cond_cone_ok,
        "brita": brita,
        "escavacao": escavacao,
        "D_efetivo": D_efetivo,
        "H_efetivo": H_efetivo,
        "bitola_N1_mm": bitola_N1_mm,
        "bitola_N2_mm": bitola_N2_mm,
        "num_barras_N1": num_barras_N1,
        "As_N1_cm2": As_N1_cm2,
        "As_total_N1_cm2": As_total_N1_cm2,
        "num_estribos": num_estribos,
        "As_N2_cm2": As_N2_cm2,
        "comprimento_N1_m": comprimento_N1_m,
        "comprimento_N2_m": comprimento_N2_m,
        "Peso_concreto": Peso_concreto,
        "Rz_vertical": Rz_vertical,
        "cap_vertical": cap_vertical,
        "FS_vertical_solo": FS_vertical_solo,
    }

    return resultados


# ======================================================================================
# FUNÇÕES DE CÁLCULO - SAPATA / RADIER
# ======================================================================================

def calcula_sapata(params: dict) -> dict:
    """
    Cálculo da fundação em sapata conforme o script MATLAB fornecido,
    ajustando unidades e pesos (γ_conc) de forma consistente.
    """

    # Geometria
    Px = params["Px"]
    Py = params["Py"]
    Pz = params["Pz"]
    Sx = params["Sx"]
    Sy = params["Sy"]
    Sz = params["Sz"]

    B = Sx
    L = Sy
    Abase = B * L

    Volume_concreto = Px * Py * Pz + Sx * Sy * Sz

    # Solo / SPT
    NSPT = params["NSPT"]
    oadm = NSPT / 5.0  # kgf/cm²

    # Estrutura
    H_total = params["H_total"]
    L_est_equip = params["L_est_equip"]
    A_vento = H_total * L_est_equip

    # Vento / cabos
    V_kmh = params["V_kmh"]
    S1 = params["S1"]
    S2 = params["S2"]
    S3 = params["S3"]
    H_tracionamento = params["H_tracionamento"]
    Tcabo = params["Tcabo"]
    Ncabos = params["Ncabos"]
    Angulo_tracao = params["Angulo_tracao"]
    F_ext = params["F_ext"]

    # Concreto / aço / pesos
    fck = params["fck"]
    cobrimento_cm = params["cobrimento_cm"]
    Peso_Estrutura_Equip = params["Peso_Estrutura_Equip"]
    gamma_conc = params["gamma_conc"]

    Solo = params["Solo"]
    y_agua = params["y_agua"]

    # Geometria vertical
    H_estrutura = H_total
    H_livre_vento = H_estrutura / 2.0

    # Vento
    V_ms = V_kmh * (1000 / 3600.0)
    vk = V_ms * S1 * S2 * S3
    q = 0.613 * vk ** 2  # N/m²
    F_yvento = q * A_vento * 0.101972  # N→kgf
    Mvento = H_livre_vento * F_yvento

    # Cabos
    Tcabos = (Tcabo * Ncabos)
    TcabosX = Tcabos * math.cos(math.radians(Angulo_tracao))
    TcabosY = Tcabos * math.sin(math.radians(Angulo_tracao))

    McabosX = TcabosX * H_tracionamento
    McabosY = TcabosY * H_tracionamento

    Mfext = F_ext * H_estrutura

    Mtotal_y = Mvento + Mfext + McabosY
    Mtotal_x = McabosX

    F_x = Mtotal_x / H_estrutura if H_estrutura != 0 else 0.0
    F_y = Mtotal_y / H_estrutura if H_estrutura != 0 else 0.0

    # Concreto (MPa → kgf/cm²)
    fcd = (fck * 10.197) / 1.4  # kgf/cm²
    fct = 0.3 * (fck ** (2 / 3)) * 10.197  # kgf/cm² (ref apenas)
    trd = 0.27 * fcd  # kgf/cm² (modelo simplificado de cisalhamento)

    # Peso próprio da sapata
    Peso_concreto = Volume_concreto * gamma_conc
    Peso_Total = Peso_Estrutura_Equip + Peso_concreto

    # Excentricidade global (y)
    e = Mtotal_y / Peso_Total if Peso_Total != 0 else 0.0

    # Tensões nos topos (kgf/m²)
    sigma_sup = (Peso_Total / Abase) + (6 * Mtotal_y) / (B * L ** 2)
    sigma_inf = (Peso_Total / Abase) - (6 * Mtotal_y) / (B * L ** 2)

    sigma_sup_kgfcm2 = sigma_sup / 10000.0
    sigma_inf_kgfcm2 = sigma_inf / 10000.0

    e_lim = B / 6.0
    excentricidade_ok = e <= e_lim
    tensao_sup_ok = sigma_sup_kgfcm2 <= oadm
    tensao_inf_ok = sigma_inf_kgfcm2 >= 0.0

    # Tensão média
    om = Peso_Total / Abase  # kgf/m²

    # Módulos resistentes
    Wx = (B * L ** 2) / 6.0
    Wy = (L * B ** 2) / 6.0

    sigma_Mx = Mtotal_x / Wx if Wx != 0 else 0.0
    sigma_My = Mtotal_y / Wy if Wy != 0 else 0.0

    omax = om + sigma_Mx + sigma_My
    omin = om - sigma_Mx - sigma_My

    oadm_m2 = oadm * 10000.0

    omax_ok = omax <= oadm_m2
    omin_ok = omin >= 0.0

    # Cisalhamento na sapata (modelo simplificado: esforço cortante global / perímetro * d)
    u = 2 * (B + L)  # perímetro em torno da área carregada (aprox.)
    d_v = 0.8 * Sz   # profundidade útil aproximada (m)
    if u > 0 and d_v > 0:
        v = Peso_Total / (u * d_v * 10000.0)  # kgf/cm² (m²→cm²)
    else:
        v = 0.0
    cisalhamento_ok = v <= trd

    # Altura geométrica mínima (critério empírico)
    Hsapata = (Sx - Px) / (2 * math.tan(math.radians(45.0))) if Sx > Px else 0.0
    altura_ok = Sz >= Hsapata

    # Capacidade vertical (FS do solo)
    cap_vertical = oadm * Abase * 10000.0 
    FS_vertical = cap_vertical / Peso_Total if Peso_Total != 0 else float("inf")

    # Distribuição de tensões no solo (para gráfico)
    Lx = Sx
    By = Sy
    A_area = B * L
    Ix = (By * Lx ** 3) / 12.0
    Iy = (Lx * By ** 3) / 12.0

    # Armaduras (revisadas – por metro, cm²/m)
    cobrimento_m = cobrimento_cm / 100.0

    # Salientes (saliência da sapata em relação ao pedestal)
    a_x = max((B - Px) / 2.0, 0.0)
    a_y = max((L - Py) / 2.0, 0.0)

    # Usa a tensão máxima de compressão como pressão de dimensionamento (kgf/m²)
    q_max = sigma_sup if sigma_sup > 0 else om

    # Momento de engastamento na face do pedestal (uniforme q)
    # M = q * a² / 2 (kgf·m por metro)
    M_x_kgfm = q_max * a_x ** 2 / 2.0
    M_y_kgfm = q_max * a_y ** 2 / 2.0

    # Profundidade útil
    d_x_m = Sz - cobrimento_m - 0.01 / 2.0
    d_y_m = Sz - cobrimento_m - 0.01 / 2.0
    d_x_cm = max(d_x_m * 100.0, 1.0)
    d_y_cm = max(d_y_m * 100.0, 1.0)

    # Converte momentos para kgf·cm/m
    M_x_kgfcm = M_x_kgfm * 100.0
    M_y_kgfcm = M_y_kgfm * 100.0

    fyd = 500.0 / 1.15  # kgf/cm²

    def calc_As(M_kgfcm, d_cm):
        denom = 0.85 * d_cm * fcd
        return M_kgfcm / denom if denom != 0 else 0.0

    As_x = calc_As(M_x_kgfcm, d_x_cm)  # cm²/m
    As_y = calc_As(M_y_kgfcm, d_y_cm)  # cm²/m

    # Armadura mínima e máxima (norma – faixas)
    bw_cm = 100.0  # largura de faixa = 1 m
    As_min_x = 0.0015 * bw_cm * d_x_cm  # cm²/m
    As_min_y = 0.0015 * bw_cm * d_y_cm  # cm²/m
    As_max = 0.04 * bw_cm * min(d_x_cm, d_y_cm)  # cm²/m

    resultados = {
        "Px": Px, "Py": Py, "Pz": Pz,
        "Sx": Sx, "Sy": Sy, "Sz": Sz,
        "B": B, "L": L, "Abase": Abase,
        "Volume_concreto": Volume_concreto,
        "NSPT": NSPT,
        "oadm": oadm,
        "H_total": H_total,
        "L_est_equip": L_est_equip,
        "A_vento": A_vento,
        "V_kmh": V_kmh,
        "V_ms": V_ms,
        "vk": vk,
        "q": q,
        "F_yvento": F_yvento,
        "Mvento": Mvento,
        "Tcabos": Tcabos,
        "TcabosX": TcabosX,
        "TcabosY": TcabosY,
        "McabosX": McabosX,
        "McabosY": McabosY,
        "Mfext": Mfext,
        "Mtotal_x": Mtotal_x,
        "Mtotal_y": Mtotal_y,
        "F_x": F_x,
        "F_y": F_y,
        "fcd": fcd,
        "trd": trd,
        "fct": fct,
        "Peso_concreto": Peso_concreto,
        "Peso_Estrutura_Equip": Peso_Estrutura_Equip,
        "Peso_Total": Peso_Total,
        "e": e,
        "e_lim": e_lim,
        "sigma_sup": sigma_sup,
        "sigma_inf": sigma_inf,
        "sigma_sup_kgfcm2": sigma_sup_kgfcm2,
        "sigma_inf_kgfcm2": sigma_inf_kgfcm2,
        "excentricidade_ok": excentricidade_ok,
        "tensao_sup_ok": tensao_sup_ok,
        "tensao_inf_ok": tensao_inf_ok,
        "om": om,
        "Wx": Wx,
        "Wy": Wy,
        "sigma_Mx": sigma_Mx,
        "sigma_My": sigma_My,
        "omax": omax,
        "omin": omin,
        "oadm_m2": oadm_m2,
        "omax_ok": omax_ok,
        "omin_ok": omin_ok,
        "u": u,
        "v": v,
        "cisalhamento_ok": cisalhamento_ok,
        "Hsapata": Hsapata,
        "altura_ok": altura_ok,
        "cap_vertical": cap_vertical,
        "FS_vertical": FS_vertical,
        "Lx": Lx,
        "By": By,
        "A_area": A_area,
        "Ix": Ix,
        "Iy": Iy,
        "As_x": As_x,
        "As_y": As_y,
        "As_min_x": As_min_x,
        "As_min_y": As_min_y,
        "As_max": As_max,
        "Solo": Solo,
        "y_agua": y_agua,
    }

    return resultados


# ======================================================================================
# FUNÇÕES DE CÁLCULO - BASE / BACIA TRANSFORMADOR
# ======================================================================================

def calcula_base_bacia_trafo(params: dict) -> dict:
    """
    Implementa em Python o script MATLAB fornecido para base/bacia de transformador pesado.
    Mantém a lógica de unidades:
      - Pesos em tf (tonelada-força)
      - Tensões em kgf/cm²
      - Dimensões em m
    """

    # Dados do transformador
    Peso_transformador_tf = params["Peso_transformador_tf"]
    Volume_oleo_litros = params["Volume_oleo_litros"]

    # Solo
    sigma_adm_superficie = params["sigma_adm_superficie"]
    sigma_adm_profundidade = params["sigma_adm_profundidade"]
    profundidade_escavacao = params["profundidade_escavacao"]

    # Materiais (em tf/m³)
    Densidade_brita_tf_m3 = params["Densidade_brita_tf_m3"]
    densidade_concreto_tf_m3 = params["densidade_concreto_tf_m3"]

    # Radier / pedestais
    L_radier_principal = params["L_radier_principal"]
    W_radier_principal = params["W_radier_principal"]
    H_radier_principal = params["H_radier_principal"]

    L_pedestal = params["L_pedestal"]
    W_pedestal = params["W_pedestal"]
    H_pedestal = params["H_pedestal"]
    espacamento_entre_pedestais = params["espacamento_entre_pedestais"]

    # Bacia
    Comprimento_bacia = params["Comprimento_bacia"]
    Largura_bacia = params["Largura_bacia"]
    Altura_bacia = params["Altura_bacia"]

    # Estacas
    diametro_estaca = params["diametro_estaca"]
    profundidade_estaca = params["profundidade_estaca"]
    usar_blocos = params["usar_blocos"]

    # ===================== CÁLCULOS INICIAIS =====================

    Area_radier_principal = L_radier_principal * W_radier_principal  # m²
    Area_radier_principal_cm2 = Area_radier_principal * 10000.0      # cm²
    Area_pedestal = L_pedestal * W_pedestal * 2.0                    # m²
    area_radier_base = Area_pedestal

    # Volumes
    Vol_radier_principal = Area_radier_principal * H_radier_principal
    Vol_pedestal = Area_pedestal * H_pedestal
    Vol_total_concreto = Vol_radier_principal + Vol_pedestal  # sem blocos ainda

    # Pesos em tf
    Peso_radier_principal_tf = Vol_radier_principal * densidade_concreto_tf_m3
    Peso_pedestal_tf = Vol_pedestal * densidade_concreto_tf_m3
    Peso_total_fundacao_tf = Peso_radier_principal_tf + Peso_pedestal_tf

    Peso_brita_tf = Area_radier_principal * H_radier_principal * Densidade_brita_tf_m3

    Peso_total_tf = Peso_transformador_tf + Peso_total_fundacao_tf + Peso_brita_tf

    # Tensão média no solo (superfície) em kgf/cm²
    sigma_medio_kgfcm2 = (Peso_total_tf * 1000.0) / Area_radier_principal_cm2

    # Casos de momento
    casos = []
    # Caso 1
    M1 = 2.25 * Peso_transformador_tf / 2.0  # tf.m
    casos.append({"descricao": "Caso 1 - Carga vertical + momento pequeno", "M_tf_m": M1})
    # Caso 2
    M2 = 1.25 * Peso_transformador_tf / 2.0
    casos.append({"descricao": "Caso 2 - Carga vertical + momento médio", "M_tf_m": M2})
    # Caso 3
    M3 = Peso_transformador_tf + Peso_total_fundacao_tf * 0.8
    casos.append({"descricao": "Caso 3 - Carga vertical + momento máximo", "M_tf_m": M3})

    W_resistente = W_radier_principal * L_radier_principal ** 2 / 6.0  # m³

    for c in casos:
        M = c["M_tf_m"]
        sigma_max_tf_m2 = (Peso_total_tf / (area_radier_base * 2.0)) + (M / W_resistente)
        sigma_max_kgfcm2 = sigma_max_tf_m2 * 1000.0 / 10000.0
        c["sigma_max_kgfcm2"] = sigma_max_kgfcm2
        c["status"] = "ATENDIDO" if sigma_max_kgfcm2 <= sigma_adm_superficie else "EXCEDIDO"

    sigma_max_pior_kgfcm2 = max(c["sigma_max_kgfcm2"] for c in casos)

    # Decisão sobre uso de estacas
    usar_estacas = any(c["status"] == "EXCEDIDO" for c in casos)

    num_estacas = 0
    n_colunas = 0
    n_linhas = 0
    capacidade_estaca_kgf = 0.0
    carga_por_estaca_kgf = 0.0
    FS_estacas = 0.0
    peso_total_aco_estacas_kg = 0.0
    Vol_total_blocos = 0.0
    Peso_total_blocos_tf = 0.0
    Peso_total_aco_blocos_kg = 0.0

    if usar_estacas:
        # Capacidade geotécnica (versão "correta" do script)
        area_estaca = math.pi * (diametro_estaca / 2.0) ** 2  # m²
        capacidade_estaca_kgf = 16.5 * sigma_adm_profundidade * 10000.0 * area_estaca

        carga_total_kgf = Peso_total_tf * 1000.0
        FS = 1.4
        num_estacas = math.ceil((carga_total_kgf * FS) / capacidade_estaca_kgf)

        # Ajustar para número par
        if num_estacas % 2 != 0:
            num_estacas += 1

        n_colunas = 2
        n_linhas = math.ceil(num_estacas / n_colunas)
        num_estacas = n_colunas * n_linhas
        carga_por_estaca_kgf = carga_total_kgf / num_estacas
        FS_estacas = capacidade_estaca_kgf / carga_por_estaca_kgf if carga_por_estaca_kgf != 0 else 0.0

        # Armadura estacas (aproximação)
        area_aco_estaca_cm2 = (0.008 * math.pi * (diametro_estaca * 100.0) ** 2) / 4.0
        peso_aco_estaca_kg = area_aco_estaca_cm2 * profundidade_estaca * 7850.0 / 1000.0
        peso_total_aco_estacas_kg = peso_aco_estaca_kg * num_estacas

        # Blocos de coroamento (opcional)
        if usar_blocos:
            altura_bloco = 0.50  # m
            largura_bloco = diametro_estaca + 0.30
            comprimento_bloco = diametro_estaca + 0.30
            vol_bloco = comprimento_bloco * largura_bloco * altura_bloco
            peso_bloco_tf = vol_bloco * densidade_concreto_tf_m3
            area_aco_bloco_cm2 = 0.0015 * vol_bloco * 1_000_000.0
            peso_aco_bloco_kg = area_aco_bloco_cm2 * 7850.0 / 1_000_000.0

            Vol_total_blocos = vol_bloco * num_estacas
            Peso_total_blocos_tf = peso_bloco_tf * num_estacas
            Peso_total_aco_blocos_kg = peso_aco_bloco_kg * num_estacas

            Vol_total_concreto += Vol_total_blocos
        else:
            Vol_total_blocos = 0.0
            Peso_total_blocos_tf = 0.0
            Peso_total_aco_blocos_kg = 0.0

    # ===================== BACIA DE CONTENÇÃO =====================

    Area_bacia = Comprimento_bacia * Largura_bacia
    Volume_util_bacia_m3 = Area_bacia * Altura_bacia * 0.80  # 20% folga
    target_volume_m3 = 0.20 * Volume_oleo_litros / 1000.0   # 20% volume óleo
    bacia_atende = Volume_util_bacia_m3 >= target_volume_m3

    # Peso da bacia (apenas paredes/alares, sem radier)
    Volume_bacia_total_m3 = Comprimento_bacia * Largura_bacia * Altura_bacia
    Volume_bacia_paredes_m3 = Volume_bacia_total_m3 - Area_radier_principal * Altura_bacia
    Peso_bacia_tf = Volume_bacia_paredes_m3 * densidade_concreto_tf_m3

    # ===================== ARMADURAS DA FUNDAÇÃO DIRETA =====================

    area_aco_radier_cm2 = 0.0015 * Vol_radier_principal * 1_000_000.0
    peso_aco_radier_kg = area_aco_radier_cm2 * 7850.0 / 1_000_000.0

    area_aco_pedestal_cm2 = 0.0020 * Vol_pedestal * 1_000_000.0
    peso_aco_pedestal_kg = area_aco_pedestal_cm2 * 7850.0 / 1_000_000.0

    peso_total_aco_kg = (
        peso_aco_radier_kg
        + peso_aco_pedestal_kg
        + peso_total_aco_estacas_kg
        + Peso_total_aco_blocos_kg
    )

    tipo_fundacao = "Estacas" if usar_estacas else "Direta"

    resultados = {
        # Entrada principal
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
        "L_pedestal": L_pedestal,
        "W_pedestal": W_pedestal,
        "H_pedestal": H_pedestal,
        "espacamento_entre_pedestais": espacamento_entre_pedestais,

        "Comprimento_bacia": Comprimento_bacia,
        "Largura_bacia": Largura_bacia,
        "Altura_bacia": Altura_bacia,

        "diametro_estaca": diametro_estaca,
        "profundidade_estaca": profundidade_estaca,
        "usar_blocos": usar_blocos,

        # Geometria e pesos
        "Area_radier_principal_m2": Area_radier_principal,
        "Area_radier_principal_cm2": Area_radier_principal_cm2,
        "Area_pedestal_m2": Area_pedestal,
        "Vol_radier_principal_m3": Vol_radier_principal,
        "Vol_pedestal_m3": Vol_pedestal,
        "Vol_total_concreto_m3": Vol_total_concreto,
        "Vol_total_blocos_m3": Vol_total_blocos,
        "Peso_radier_principal_tf": Peso_radier_principal_tf,
        "Peso_pedestal_tf": Peso_pedestal_tf,
        "Peso_total_fundacao_tf": Peso_total_fundacao_tf,
        "Peso_brita_tf": Peso_brita_tf,
        "Peso_total_tf": Peso_total_tf,
        "Peso_bacia_tf": Peso_bacia_tf,

        # Tensões e casos
        "sigma_medio_kgfcm2": sigma_medio_kgfcm2,
        "casos": casos,
        "sigma_max_pior_kgfcm2": sigma_max_pior_kgfcm2,

        # Estacas
        "usar_estacas": usar_estacas,
        "num_estacas": num_estacas,
        "n_colunas": n_colunas,
        "n_linhas": n_linhas,
        "capacidade_estaca_kgf": capacidade_estaca_kgf,
        "carga_por_estaca_kgf": carga_por_estaca_kgf,
        "FS_estacas": FS_estacas,
        "peso_total_aco_estacas_kg": peso_total_aco_estacas_kg,
        "Peso_total_blocos_tf": Peso_total_blocos_tf,
        "Peso_total_aco_blocos_kg": Peso_total_aco_blocos_kg,

        # Bacia
        "Area_bacia_m2": Area_bacia,
        "Volume_util_bacia_m3": Volume_util_bacia_m3,
        "target_volume_m3": target_volume_m3,
        "bacia_atende": bacia_atende,

        # Armaduras
        "peso_aco_radier_kg": peso_aco_radier_kg,
        "peso_aco_pedestal_kg": peso_aco_pedestal_kg,
        "peso_total_aco_kg": peso_total_aco_kg,

        # Resumo
        "tipo_fundacao": tipo_fundacao,
    }

    return resultados


# ======================================================================================
# FUNÇÕES DE PLOTAGEM
# ======================================================================================

def plot_tubulao_3d(D: float, H: float):
    fig = plt.figure(figsize=(5, 5))
    ax = fig.add_subplot(111, projection='3d')

    r = D / 2.0
    z = np.linspace(0, H, 50)
    theta = np.linspace(0, 2 * np.pi, 50)
    Z, Theta = np.meshgrid(z, theta)
    X = r * np.cos(Theta)
    Y = r * np.sin(Theta)

    ax.plot_surface(X, Y, Z, linewidth=0, antialiased=True)

    ax.set_xlabel('X (m)')
    ax.set_ylabel('Y (m)')
    ax.set_zlabel('Z (m)')
    ax.set_title('Modelo 3D do Tubulão')
    ax.set_box_aspect((1, 1, H / D if D > 0 else 1))

    return fig


def plot_tensoes_3d(oadm: float, D: float):
    fig = plt.figure(figsize=(5, 5))
    ax = fig.add_subplot(111, projection='3d')

    X, Y = np.meshgrid(np.linspace(-1, 1, 40), np.linspace(-1, 1, 40))
    Tensao = oadm * np.exp(-((X ** 2 + Y ** 2) / D))

    ax.plot_surface(X, Y, Tensao, cmap='viridis')
    ax.set_xlabel('X (m)')
    ax.set_ylabel('Y (m)')
    ax.set_zlabel('Tensão (kgf/cm²)')
    ax.set_title('Distribuição de Tensões no Solo')

    return fig


def plot_sapata_3d(Px, Py, Pz, Sx, Sy, Sz):
    """Sapata 3D: bloco inferior (Sx,Sy,Sz) + pedestal (Px,Py,Pz) centralizado."""
    fig = plt.figure(figsize=(5, 5))
    ax = fig.add_subplot(111, projection='3d')

    # Base inferior
    xb = np.array([0, Sx, Sx, 0, 0])
    yb = np.array([0, 0, Sy, Sy, 0])
    zb0 = np.zeros_like(xb)
    zb1 = np.ones_like(xb) * Sz

    ax.plot_trisurf(xb, yb, zb0, alpha=0.4)
    ax.plot_trisurf(xb, yb, zb1, alpha=0.4)

    # Pedestal
    offsetX = (Sx - Px) / 2.0
    offsetY = (Sy - Py) / 2.0
    xp = np.array([0, Px, Px, 0, 0]) + offsetX
    yp = np.array([0, 0, Py, Py, 0]) + offsetY
    zp0 = np.ones_like(xp) * Sz
    zp1 = np.ones_like(xp) * (Sz + Pz)

    ax.plot_trisurf(xp, yp, zp0, alpha=0.6)
    ax.plot_trisurf(xp, yp, zp1, alpha=0.6)

    ax.set_xlabel('X (m)')
    ax.set_ylabel('Y (m)')
    ax.set_zlabel('Z (m)')
    ax.set_title('Modelo 3D da Sapata')
    ax.set_box_aspect((Sx, Sy, Sz + Pz))

    return fig


def plot_tensoes_sapata(res: dict):
    """Distribuição de tensões na sapata com base em om, Mvento, Mtotal_x etc."""
    fig = plt.figure(figsize=(5, 5))
    ax = fig.add_subplot(111, projection='3d')

    Lx = res["Lx"]
    By = res["By"]
    A = res["A_area"]
    Ix = res["Ix"]
    Iy = res["Iy"]
    Peso_Total = res["Peso_Total"]
    Mvento = res["Mvento"]
    Mtotal_x = res["Mtotal_x"]

    x, y = np.meshgrid(np.linspace(-Lx / 2, Lx / 2, 20),
                       np.linspace(-By / 2, By / 2, 20))

    sigma = (Peso_Total / A)
    if Ix != 0:
        sigma += (Mvento * y / Ix)
    if Iy != 0:
        sigma += (Mtotal_x * x / Iy)

    ax.plot_surface(x, y, sigma, cmap='jet', edgecolor='none')
    ax.set_xlabel('Largura (m)')
    ax.set_ylabel('Comprimento (m)')
    ax.set_zlabel('Tensão (kgf/m²)')
    ax.set_title('Distribuição de Tensões na Sapata')
    return fig


# -------- PLOTS ESPECÍFICOS – BASE / BACIA TRANSFORMADOR -----------------

def plot_tensoes_radier_base_trafo(res: dict):
    """Gráfico 3D da distribuição de tensões no solo sob o radier, usando o Caso 2."""
    L = res["L_radier_principal"]
    W = res["W_radier_principal"]
    sigma_medio = res["sigma_medio_kgfcm2"]
    casos = res["casos"]

    # Caso 2 (momento médio)
    caso2 = casos[1]
    M2 = caso2["M_tf_m"]  # tf.m

    W_resistente = W * L ** 2 / 6.0
    x, y = np.meshgrid(
        np.linspace(-L / 2, L / 2, 40),
        np.linspace(-W / 2, W / 2, 40)
    )

    sigma = sigma_medio + M2 * 1000.0 * y / (W_resistente * 10000.0)

    fig = plt.figure(figsize=(5, 5))
    ax = fig.add_subplot(111, projection="3d")
    surf = ax.plot_surface(x, y, sigma, cmap="turbo", edgecolor="none")
    ax.set_xlabel("Comprimento (m)")
    ax.set_ylabel("Largura (m)")
    ax.set_zlabel("σ (kgf/cm²)")
    ax.set_title("Distribuição de Tensões no Solo – Caso 2")
    fig.colorbar(surf, shrink=0.7, aspect=12)
    ax.view_init(elev=35, azim=45)
    return fig


def plot_arranjo_estacas_base_trafo(res: dict):
    """Arranjo das estacas em planta dentro do radier."""
    L = res["L_radier_principal"]
    W = res["W_radier_principal"]
    usar_estacas = res["usar_estacas"]
    n_linhas = res["n_linhas"]
    n_colunas = res["n_colunas"]
    num_estacas = res["num_estacas"]

    fig, ax = plt.subplots(figsize=(5, 5))
    ax.set_aspect("equal")

    # Radier
    ax.add_patch(
        plt.Rectangle((0, 0), L, W, fill=False, edgecolor="k", linewidth=1.5)
    )

    if usar_estacas and num_estacas > 0:
        espacamento_x = L / (n_linhas + 1)
        espacamento_y = W / (n_colunas + 1)

        x_estacas = np.linspace(espacamento_x, L - espacamento_x, n_linhas)
        y_estacas = np.linspace(espacamento_y, W - espacamento_y, n_colunas)
        X, Y = np.meshgrid(x_estacas, y_estacas)

        ax.scatter(X, Y, s=80)
        # Numeração
        idx = 1
        for j in range(n_colunas):
            for i in range(n_linhas):
                ax.text(
                    X[j, i],
                    Y[j, i] + 0.15,
                    f"E{idx}",
                    ha="center",
                    va="bottom",
                    fontsize=8,
                )
                idx += 1

        ax.set_title(f"Arranjo das Estacas ({num_estacas} estacas)")
    else:
        ax.set_title("Fundação Direta - Sem Estacas")

    ax.set_xlabel("Comprimento (m)")
    ax.set_ylabel("Largura (m)")
    ax.grid(True)
    return fig


def plot_3d_fundacao_base_trafo(res: dict):
    """Visualização 3D da fundação (radier, pedestais e estacas)."""
    L_radier = res["L_radier_principal"]
    W_radier = res["W_radier_principal"]
    H_radier = res["H_radier_principal"]
    L_ped = res["L_pedestal"]
    W_ped = res["W_pedestal"]
    H_ped = res["H_pedestal"]
    espac_ped = res["espacamento_entre_pedestais"]
    usar_estacas = res["usar_estacas"]
    n_linhas = res["n_linhas"]
    n_colunas = res["n_colunas"]
    diam_estaca = res["diametro_estaca"]
    prof_estaca = res["profundidade_estaca"]

    fig = plt.figure(figsize=(6, 5))
    ax = fig.add_subplot(111, projection="3d")

    # Radier: z negativo (abaixo da cota 0)
    verts = np.array([
        [0, 0, 0],
        [L_radier, 0, 0],
        [L_radier, W_radier, 0],
        [0, W_radier, 0],
        [0, 0, -H_radier],
        [L_radier, 0, -H_radier],
        [L_radier, W_radier, -H_radier],
        [0, W_radier, -H_radier],
    ])
    faces = np.array([
        [0, 1, 2, 3],  # topo
        [4, 5, 6, 7],  # base
        [0, 1, 5, 4],
        [1, 2, 6, 5],
        [2, 3, 7, 6],
        [3, 0, 4, 7],
    ])
    ax.add_collection3d(
        Poly3DCollection(
            verts[faces],
            facecolor=(0.8, 0.8, 0.8),
            edgecolor="k",
            linewidths=0.7,
            alpha=1.0,
    )
)
  

    # Dois pedestais acima do radier (z positivo)
    offset_x = (L_radier - L_ped) / 2.0
    espaco_total = W_radier - 2 * W_ped - espac_ped
    offset_y_ped1 = espaco_total / 2.0
    offset_y_ped2 = offset_y_ped1 + W_ped + espac_ped

    for offset_y in [offset_y_ped1, offset_y_ped2]:
        v_ped = np.array([
            [offset_x, offset_y, 0],
            [offset_x + L_ped, offset_y, 0],
            [offset_x + L_ped, offset_y + W_ped, 0],
            [offset_x, offset_y + W_ped, 0],
            [offset_x, offset_y, H_ped],
            [offset_x + L_ped, offset_y, H_ped],
            [offset_x + L_ped, offset_y + W_ped, H_ped],
            [offset_x, offset_y + W_ped, H_ped],
        ])
        ax.add_collection3d(
            Poly3DCollection(
                v_ped[faces],
                facecolor=(0.6, 0.6, 0.6),
                edgecolor="k",
                linewidths=0.7,
                alpha=1.0,
    )
)

       
    # Estacas
    if usar_estacas and n_linhas > 0 and n_colunas > 0:
        espacamento_x = L_radier / (n_linhas + 1)
        espacamento_y = W_radier / (n_colunas + 1)
        x_estacas = np.linspace(espacamento_x, L_radier - espacamento_x, n_linhas)
        y_estacas = np.linspace(espacamento_y, W_radier - espacamento_y, n_colunas)
        X, Y = np.meshgrid(x_estacas, y_estacas)

        for i in range(X.size):
            x0 = X.flat[i]
            y0 = Y.flat[i]
            z0 = -H_radier - prof_estaca

            theta = np.linspace(0, 2 * np.pi, 20)
            z_cyl = np.linspace(z0, -H_radier, 10)
            Theta, Z = np.meshgrid(theta, z_cyl)
            R = diam_estaca / 2.0
            Xc = x0 + R * np.cos(Theta)
            Yc = y0 + R * np.sin(Theta)

            ax.plot_surface(
                Xc, Yc, Z, edgecolor="none", alpha=0.9
            )

    ax.set_xlabel("Comprimento (m)")
    ax.set_ylabel("Largura (m)")
    ax.set_zlabel("Altura (m)")
    ax.set_title("Visualização 3D da Fundação do Transformador")
    ax.set_box_aspect((L_radier, W_radier, H_ped + H_radier + prof_estaca))
    ax.view_init(elev=20, azim=35)
    return fig


def plot_recalque_estacas_base_trafo(res: dict):
    """Gráfico didático comparando recalque com/sem bloco de coroamento."""
    num_estacas = res["num_estacas"]
    if not res["usar_estacas"] or num_estacas <= 0:
        fig, ax = plt.subplots(figsize=(5, 4))
        ax.text(
            0.5,
            0.5,
            "Sem estacas – recalque não avaliado aqui.",
            ha="center",
            va="center",
        )
        ax.axis("off")
        return fig

    estacas = np.arange(1, num_estacas + 1)
    recalque_sem_bloco = np.linspace(10, 20, num_estacas)
    recalque_com_bloco = np.linspace(5, 12, num_estacas)

    fig, ax = plt.subplots(figsize=(6, 4))
    ax.plot(
        estacas,
        recalque_sem_bloco,
        "-o",
        linewidth=2,
        label="Sem bloco de coroamento",
    )
    ax.plot(
        estacas,
        recalque_com_bloco,
        "-s",
        linewidth=2,
        label="Com bloco de coroamento",
    )

    ax.set_xlabel("Número da Estaca")
    ax.set_ylabel("Recalque Estimado (mm)")
    ax.set_title("Comparação de Recalque nas Estacas")
    ax.grid(True)
    ax.legend(loc="best")
    return fig


# ======================================================================================
# RELATÓRIOS HTML
# ======================================================================================

def generate_html_report_tubulao(meta: dict, params: dict, res: dict) -> str:
    atende_cisalhamento = "ATENDE" if res["verif_cisalhamento_ok"] else "NÃO ATENDE"
    atende_grenoble = "ATENDE" if res["cond_grenoble_ok"] else "NÃO ATENDE"
    atende_sulzberger = "ATENDE" if res["cond_sulzberger_ok"] else "NÃO ATENDE"
    atende_cone = "ATENDE" if res["cond_cone_ok"] else "NÃO ATENDE"
    atende_vertical = "ATENDE" if res["FS_vertical_solo"] >= 1.0 else "NÃO ATENDE"

    data_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>Memória de Cálculo - Tubulão Curto</title>
<style>
body {{
    font-family: Arial, Helvetica, sans-serif;
    margin: 24px;
    line-height: 1.5;
}}
h1, h2, h3 {{ color: #222; }}
table {{
    border-collapse: collapse;
    width: 100%;
    margin-bottom: 16px;
}}
table, th, td {{ border: 1px solid #ccc; }}
th, td {{
    padding: 6px 8px;
    text-align: left;
}}
.ok {{ color: green; font-weight: bold; }}
.nok {{ color: red; font-weight: bold; }}
.header-box {{
    border: 1px solid #ddd;
    padding: 12px;
    margin-bottom: 16px;
    background-color: #fafafa;
}}
</style>
</head>
<body>

<div class="header-box">
    <h1>Memória de Cálculo de Fundação - Tubulão Curto</h1>
    <p><strong>Cliente:</strong> {meta["cliente"]}</p>
    <p><strong>Projeto:</strong> {meta["projeto"]}</p>
    <p><strong>Documento:</strong> {meta["documento"]}</p>
    <p><strong>Referência:</strong> {meta["referencia"]}</p>
    <p><strong>Data/Hora:</strong> {data_str}</p>
    <p><strong>Autor:</strong> BK Engenharia e Tecnologia - Márcio Knopp</p>
</div>

<h2>1. Dados de Entrada</h2>
<table>
<tr><th>Parâmetro</th><th>Valor</th><th>Unidade</th></tr>
<tr><td>SPT (NSPT - média últimos 30 cm)</td><td>{params["NSPT"]:.2f}</td><td>-</td></tr>
<tr><td>H1</td><td>{params["H1"]:.2f}</td><td>m</td></tr>
<tr><td>H2</td><td>{params["H2"]:.2f}</td><td>m</td></tr>
<tr><td>H3</td><td>{params["H3"]:.2f}</td><td>m</td></tr>
<tr><td>H</td><td>{res["H"]:.2f}</td><td>m</td></tr>
<tr><td>Diâmetro D</td><td>{params["D"]:.2f}</td><td>m</td></tr>
<tr><td>Número de bases</td><td>{params["N_bases"]}</td><td>-</td></tr>
<tr><td>Altura total estrutura+equip.</td><td>{params["H_total"]:.2f}</td><td>m</td></tr>
<tr><td>Largura projetada ao vento</td><td>{params["L_est_equip"]:.2f}</td><td>m</td></tr>
<tr><td>fck</td><td>{params["fck"]:.2f}</td><td>MPa</td></tr>
<tr><td>Peso total (estrutura+equip.)</td><td>{params["Peso_Total"]:.2f}</td><td>kgf</td></tr>
<tr><td>Solo (γ nat)</td><td>{params["Solo"]:.2f}</td><td>kgf/m³</td></tr>
<tr><td>Empuxo (γ água)</td><td>{params["y_agua"]:.2f}</td><td>kgf/m³</td></tr>
<tr><td>Coesão c</td><td>{params["c_solo"]:.2f}</td><td>kgf/m²</td></tr>
<tr><td>Ângulo de atrito interno</td><td>{params["ang_atrito"]:.2f}</td><td>graus</td></tr>
<tr><td>Velocidade do vento</td><td>{params["V_kmh"]:.2f}</td><td>km/h</td></tr>
</table>

<h2>2. Tensão Admissível do Solo</h2>
<p><strong>Equação:</strong> σ_adm = NSPT / 5</p>
<p><strong>Resultado:</strong> σ_adm = {res["oadm"]:.2f} kgf/cm²</p>

<h2>3. Geometria e Pesos</h2>
<ul>
<li>Profundidade total H = {res["H"]:.2f} m</li>
<li>Área da base S = {res["Sfund"]:.4f} m²</li>
<li>Volume de concreto = {res["Volume_concreto"]:.4f} m³</li>
<li>Peso do concreto = {res["Peso_concreto"]:.2f} kgf</li>
</ul>

<h2>4. Reações na Fundação</h2>
<ul>
<li>Rz = {res["Rz_vertical"]:.2f} kgf</li>
<li>Capacidade vertical Rd = {res["cap_vertical"]:.2f} kgf</li>
<li>FS_vertical_solo = {res["FS_vertical_solo"]:.2f} →
<span class="{ 'ok' if atende_vertical == 'ATENDE' else 'nok' }">{atende_vertical}</span></li>
<li>Rx ≈ {res["F_x"]:.2f} kgf, Ry ≈ {res["F_y"]:.2f} kgf, Mz ≈ {res["M_z"]:.2f} kgf·m</li>
</ul>

<h2>5. Cisalhamento no Concreto</h2>
<ul>
<li>twd = {res["twd"]:.4f} kgf/cm²</li>
<li>tc  = {res["tc"]:.4f} kgf/cm²</li>
<li>Verificação: twd ≤ tc →
<span class="{ 'ok' if res["verif_cisalhamento_ok"] else 'nok' }">{atende_cisalhamento}</span></li>
</ul>

<h2>6. Método de Grenoble</h2>
<ul>
<li>k = {res["k"]:.2f} kgf/m³</li>
<li>M_max = {res["M_max"]:.2f} kgf·m</li>
<li>Psu = {res["Psu"]:.2f} kgf</li>
<li>(Tcabos + Rx) = {res["Tcabos_total"] + res["F_x"]:.2f} kgf →
<span class="{ 'ok' if res["cond_grenoble_ok"] else 'nok' }">{atende_grenoble}</span></li>
</ul>

<h2>7. Método de Sulzberger</h2>
<ul>
<li>FS = {res["FS_sulzberger"]:.2f} (critério FS ≥ 1,5)</li>
<li>Verificação:
<span class="{ 'ok' if res["cond_sulzberger_ok"] else 'nok' }">{atende_sulzberger}</span></li>
</ul>

<h2>8. Método do Cone (Arrancamento)</h2>
<ul>
<li>Ra = {res["Ra"]:.2f} kgf</li>
<li>Tração atuante (Tcabos + Rx) = {res["Tcabos_total"] + res["F_x"]:.2f} kgf</li>
<li>Verificação:
<span class="{ 'ok' if res["cond_cone_ok"] else 'nok' }">{atende_cone}</span></li>
</ul>

<h2>9. Armaduras</h2>
<ul>
<li>N1: {res["num_barras_N1"]} barras φ{res["bitola_N1_mm"]:.1f} mm (As_total ≈ {res["As_total_N1_cm2"]:.2f} cm²)</li>
<li>N2: {res["num_estribos"]} estribos φ{res["bitola_N2_mm"]:.1f} mm (As_total ≈ {res["As_N2_cm2"]:.2f} cm²/m)</li>
</ul>

<h2>10. Insumos</h2>
<ul>
<li>Volume de concreto: {res["Volume_concreto"]:.3f} m³</li>
<li>Brita de fundo: {res["brita"]:.3f} m³</li>
<li>Escavação: {res["escavacao"]:.3f} m³</li>
</ul>

<hr>
<p>Relatório gerado automaticamente por BK Engenharia e Tecnologia.</p>
</body>
</html>
"""
    return html


def generate_html_report_sapata(meta: dict, params: dict, res: dict) -> str:
    exc_ok = "ATENDE" if res["excentricidade_ok"] else "NÃO ATENDE"
    sup_ok = "ATENDE" if res["tensao_sup_ok"] else "NÃO ATENDE"
    inf_ok = "ATENDE" if res["tensao_inf_ok"] else "NÃO ATENDE"
    omax_ok = "ATENDE" if res["omax_ok"] else "NÃO ATENDE"
    omin_ok = "ATENDE" if res["omin_ok"] else "NÃO ATENDE"
    cis_ok = "ATENDE" if res["cisalhamento_ok"] else "NÃO ATENDE"
    alt_ok = "ATENDE" if res["altura_ok"] else "NÃO ATENDE"
    fs_vert_ok = "ATENDE" if res["FS_vertical"] >= 1.0 else "NÃO ATENDE"

    data_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>Memória de Cálculo - Sapata</title>
<style>
body {{
    font-family: Arial, Helvetica, sans-serif;
    margin: 24px;
    line-height: 1.5;
}}
h1, h2, h3 {{
    color: #222;
}}
table {{
    border-collapse: collapse;
    width: 100%;
    margin-bottom: 16px;
}}
table, th, td {{
    border: 1px solid #ccc;
}}
th, td {{
    padding: 6px 8px;
    text-align: left;
}}
.ok {{ color: green; font-weight: bold; }}
.nok {{ color: red; font-weight: bold; }}
.header-box {{
    border: 1px solid #ddd;
    padding: 12px;
    margin-bottom: 16px;
    background-color: #fafafa;
}}
</style>
</head>
<body>

<div class="header-box">
    <h1>Memória de Cálculo de Fundação - Sapata</h1>
    <p><strong>Cliente:</strong> {meta["cliente"]}</p>
    <p><strong>Projeto:</strong> {meta["projeto"]}</p>
    <p><strong>Documento:</strong> {meta["documento"]}</p>
    <p><strong>Referência:</strong> {meta["referencia"]}</p>
    <p><strong>Data/Hora:</strong> {data_str}</p>
    <p><strong>Autor:</strong> BK Engenharia e Tecnologia - Márcio Knopp</p>
</div>

<h2>1. Dados de Entrada</h2>
<table>
<tr><th>Parâmetro</th><th>Valor</th><th>Unidade</th></tr>
<tr><td>SPT (NSPT - média últimos 30 cm)</td><td>{res["NSPT"]:.2f}</td><td>-</td></tr>
<tr><td>Px</td><td>{res["Px"]:.2f}</td><td>m</td></tr>
<tr><td>Py</td><td>{res["Py"]:.2f}</td><td>m</td></tr>
<tr><td>Pz</td><td>{res["Pz"]:.2f}</td><td>m</td></tr>
<tr><td>Sx</td><td>{res["Sx"]:.2f}</td><td>m</td></tr>
<tr><td>Sy</td><td>{res["Sy"]:.2f}</td><td>m</td></tr>
<tr><td>Sz</td><td>{res["Sz"]:.2f}</td><td>m</td></tr>
<tr><td>Área da base</td><td>{res["Abase"]:.3f}</td><td>m²</td></tr>
<tr><td>fck</td><td>{params["fck"]:.2f}</td><td>MPa</td></tr>
<tr><td>Peso Estrutura+Equip.</td><td>{res["Peso_Estrutura_Equip"]:.2f}</td><td>kgf</td></tr>
<tr><td>Peso específico do concreto</td><td>{params["gamma_conc"]:.2f}</td><td>kgf/m³</td></tr>
<tr><td>Solo (γ nat)</td><td>{res["Solo"]:.2f}</td><td>kgf/m³</td></tr>
<tr><td>Empuxo (γ água)</td><td>{res["y_agua"]:.2f}</td><td>kgf/m³</td></tr>
<tr><td>Velocidade do vento</td><td>{res["V_kmh"]:.2f}</td><td>km/h</td></tr>
</table>

<h2>2. Tensão Admissível do Solo</h2>
<p><strong>Equação:</strong> σ_adm = NSPT / 5</p>
<p><strong>Resultado:</strong> σ_adm = {res["oadm"]:.2f} kgf/cm²</p>

<h2>3. Geometria e Pesos</h2>
<ul>
<li>Volume de concreto = {res["Volume_concreto"]:.4f} m³</li>
<li>Peso do concreto = {res["Peso_concreto"]:.2f} kgf</li>
<li>Peso total (estrutura + equipamento + concreto) = {res["Peso_Total"]:.2f} kgf</li>
</ul>

<h2>4. Ações e Reações</h2>
<ul>
<li>Força de vento F_yvento = {res["F_yvento"]:.2f} kgf</li>
<li>Reações horizontais: Rx = {res["F_x"]:.2f} kgf, Ry = {res["F_y"]:.2f} kgf</li>
<li>Momentos: Mtotal_x = {res["Mtotal_x"]:.2f} kgf·m, Mtotal_y = {res["Mtotal_y"]:.2f} kgf·m</li>
<li>Reação vertical Rz = {res["Peso_Total"]:.2f} kgf</li>
<li>Capacidade vertical Rd = {res["cap_vertical"]:.2f} kgf → FS_vertical = {res["FS_vertical"]:.2f}
<span class="{ 'ok' if fs_vert_ok == 'ATENDE' else 'nok' }">{fs_vert_ok}</span></li>
</ul>

<h2>5. Verificação de Excentricidade e Tensões</h2>
<ul>
<li>Excentricidade e = {res["e"]:.3f} m (limite B/6 = {res["e_lim"]:.3f} m) →
<span class="{ 'ok' if res["excentricidade_ok"] else 'nok' }">{exc_ok}</span></li>
<li>Tensão superior σ_sup = {res["sigma_sup_kgfcm2"]:.3f} kgf/cm² (σ_adm = {res["oadm"]:.2f}) →
<span class="{ 'ok' if res["tensao_sup_ok"] else 'nok' }">{sup_ok}</span></li>
<li>Tensão inferior σ_inf = {res["sigma_inf_kgfcm2"]:.3f} kgf/cm² →
<span class="{ 'ok' if res["tensao_inf_ok"] else 'nok' }">{inf_ok}</span></li>
</ul>

<h2>6. Pressões Máximas e Mínimas</h2>
<ul>
<li>Pressão média om = {res["om"]:.2f} kgf/m²</li>
<li>Pressão máxima omax = {res["omax"]:.2f} kgf/m² (limite σ_adm = {res["oadm_m2"]:.2f} kgf/m²) →
<span class="{ 'ok' if res["omax_ok"] else 'nok' }">{omax_ok}</span></li>
<li>Pressão mínima omin = {res["omin"]:.2f} kgf/m² →
<span class="{ 'ok' if res["omin_ok"] else 'nok' }">{omin_ok}</span></li>
</ul>

<h2>7. Verificação ao Cisalhamento</h2>
<ul>
<li>Perímetro u = {res["u"]:.2f} m</li>
<li>Tensão de cisalhamento v = {res["v"]:.3f} kgf/cm²</li>
<li>Resistência de cisalhamento trd = {res["trd"]:.3f} kgf/cm²</li>
<li>Condição v ≤ trd →
<span class="{ 'ok' if res["cisalhamento_ok"] else 'nok' }">{cis_ok}</span></li>
</ul>

<h2>8. Altura da Sapata</h2>
<ul>
<li>Altura geométrica mínima H_sapata = {res["Hsapata"]:.3f} m</li>
<li>Altura adotada Sz = {res["Sz"]:.3f} m</li>
<li>Verificação Sz ≥ H_sapata →
<span class="{ 'ok' if res["altura_ok"] else 'nok' }">{alt_ok}</span></li>
</ul>

<h2>9. Armaduras (Estimativa)</h2>
<ul>
<li>As_x (necessária) ≈ {res["As_x"]:.2f} cm²/m</li>
<li>As_y (necessária) ≈ {res["As_y"]:.2f} cm²/m</li>
<li>As_mín_x ≈ {res["As_min_x"]:.2f} cm²/m</li>
<li>As_mín_y ≈ {res["As_min_y"]:.2f} cm²/m</li>
<li>As_máx ≈ {res["As_max"]:.2f} cm²/m</li>
</ul>

<h2>10. Conclusão</h2>
<p>
A sapata foi dimensionada considerando as ações verticais e horizontais (peso próprio, vento,
trações em cabos e forças externas), as propriedades do solo obtidas via SPT e a resistência
dos materiais conforme a prática corrente e as normas da ABNT (NBR 6122, NBR 6118, NBR 6123, entre outras).
</p>
<p>
As verificações de excentricidade, tensões máximas/mínimas, cisalhamento e altura geométrica
são apresentadas de forma explícita com os respectivos critérios de atendimento. Este relatório
permite rastreabilidade e defesa técnica perante agentes fiscalizadores ou auditorias.
</p>

<hr>
<p>Relatório gerado automaticamente por BK Engenharia e Tecnologia.</p>
</body>
</html>
"""
    return html


def generate_html_report_base_trafo(meta: dict, params: dict, res: dict) -> str:
    """Relatório HTML simplificado para base/bacia de transformador."""
    data_str = datetime.now().strftime("%d/%m/%Y %H:%M")

    linhas_casos = ""
    for i, c in enumerate(res["casos"], start=1):
        linhas_casos += (
            f"<tr><td>{i}</td>"
            f"<td>{c['descricao']}</td>"
            f"<td>{c['M_tf_m']:.2f}</td>"
            f"<td>{c['sigma_max_kgfcm2']:.3f}</td>"
            f"<td>{c['status']}</td></tr>\n"
        )

    bacia_status = "ATENDE" if res["bacia_atende"] else "NÃO ATENDE"
    fundacao = res["tipo_fundacao"]

    html = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="UTF-8">
<title>Memória de Cálculo - Base e Bacia do Transformador</title>
<style>
body {{
    font-family: Arial, Helvetica, sans-serif;
    margin: 24px;
    line-height: 1.5;
}}
h1, h2, h3 {{
    color: #222;
}}
table {{
    border-collapse: collapse;
    width: 100%;
    margin-bottom: 16px;
}}
table, th, td {{
    border: 1px solid #ccc;
}}
th, td {{
    padding: 6px 8px;
    text-align: left;
}}
.ok {{ color: green; font-weight: bold; }}
.nok {{ color: red; font-weight: bold; }}
.header-box {{
    border: 1px solid #ddd;
    padding: 12px;
    margin-bottom: 16px;
    background-color: #fafafa;
}}
</style>
</head>
<body>

<div class="header-box">
    <h1>Memória de Cálculo - Base e Bacia de Transformador</h1>
    <p><strong>Cliente:</strong> {meta["cliente"]}</p>
    <p><strong>Projeto:</strong> {meta["projeto"]}</p>
    <p><strong>Documento:</strong> {meta["documento"]}</p>
    <p><strong>Referência:</strong> {meta["referencia"]}</p>
    <p><strong>Data/Hora:</strong> {data_str}</p>
    <p><strong>Autor:</strong> BK Engenharia e Tecnologia - Márcio Knopp</p>
</div>

<h2>1. Dados Gerais</h2>
<ul>
<li>Peso do transformador: {res["Peso_transformador_tf"]:.2f} tf</li>
<li>Volume de óleo: {res["Volume_oleo_litros"]:.1f} L</li>
<li>σ_adm (superfície): {res["sigma_adm_superficie"]:.3f} kgf/cm²</li>
<li>σ_adm (profundidade, {res["profundidade_escavacao"]:.1f} m): {res["sigma_adm_profundidade"]:.3f} kgf/cm²</li>
</ul>

<h2>2. Radier e Pedestais</h2>
<ul>
<li>Radier: {res["L_radier_principal"]:.2f} m x {res["W_radier_principal"]:.2f} m x {res["H_radier_principal"]:.2f} m</li>
<li>Pedestais: 2 x ({res["L_pedestal"]:.2f} m x {res["W_pedestal"]:.2f} m x {res["H_pedestal"]:.2f} m)</li>
<li>Volume total de concreto (radier + pedestais + blocos se houver): {res["Vol_total_concreto_m3"]:.2f} m³</li>
<li>Peso total (trafo + fundação + brita): {res["Peso_total_tf"]:.2f} tf</li>
<li>Tensão média no solo: {res["sigma_medio_kgfcm2"]:.3f} kgf/cm²</li>
</ul>

<h2>3. Verificação de Tensões na Superfície</h2>
<table>
<tr><th>Caso</th><th>Descrição</th><th>M (tf·m)</th><th>σ_max (kgf/cm²)</th><th>Status</th></tr>
{linhas_casos}
</table>
<p>σ_max (pior caso) = {res["sigma_max_pior_kgfcm2"]:.3f} kgf/cm² (σ_adm = {res["sigma_adm_superficie"]:.3f} kgf/cm²)</p>

<h2>4. Fundação Direta x Estacada</h2>
<ul>
<li>Tipo de fundação adotado: <strong>{fundacao}</strong></li>
<li>Número de estacas: {res["num_estacas"]}</li>
<li>Capacidade geotécnica por estaca: {res["capacidade_estaca_kgf"]:.1f} kgf</li>
<li>Carga por estaca: {res["carga_por_estaca_kgf"]:.1f} kgf</li>
<li>FS (estacas): {res["FS_estacas"]:.2f}</li>
</ul>

<h2>5. Bacia de Contenção (NBR 13231)</h2>
<ul>
<li>Área da bacia: {res["Area_bacia_m2"]:.2f} m²</li>
<li>Altura: {res["Altura_bacia"]:.2f} m</li>
<li>Volume útil (80%): {res["Volume_util_bacia_m3"]:.2f} m³</li>
<li>Volume requerido (20% do óleo): {res["target_volume_m3"]:.2f} m³</li>
<li>Situação: <span class="{{'ok' if res["bacia_atende"] else 'nok'}}">{bacia_status}</span></li>
</ul>

<h2>6. Aço Total</h2>
<ul>
<li>Radier: {res["peso_aco_radier_kg"]:.1f} kg</li>
<li>Pedestais: {res["peso_aco_pedestal_kg"]:.1f} kg</li>
<li>Estacas: {res["peso_total_aco_estacas_kg"]:.1f} kg</li>
<li>Blocos de coroamento: {res["Peso_total_aco_blocos_kg"]:.1f} kg</li>
<li><strong>Total de aço: {res["peso_total_aco_kg"]:.1f} kg</strong></li>
</ul>

<hr>
<p>Relatório gerado automaticamente por BK Engenharia e Tecnologia.</p>
</body>
</html>
"""
    return html


# ======================================================================================
# INTERFACE STREAMLIT – ABAS
# ======================================================================================

def aba_tubulao_curto():
    st.subheader("Fundação em Tubulão Curto")

    with st.expander("Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente (Tubulão)", value="ENERGISA - ES", key="tub_cliente")
            projeto = st.text_input("Projeto (Tubulão)", value="Subestação LAGARTOS II", key="tub_proj")
        with col2:
            documento = st.text_input("Documento (Tubulão)", value="MC Fundação TP e TC 69kV", key="tub_doc")
            referencia = st.text_input("Referência (Tubulão)", value="ESE-2LAG-209-047 - Relatório Sondagem", key="tub_ref")

    st.markdown("---")
    st.markdown("### Dados de entrada – Tubulão")

    with st.form("form_tubulao"):
        col1, col2, col3 = st.columns(3)

        with col1:
            NSPT = st.number_input("SPT (NSPT - média dos últimos 30 cm)", value=6.0, min_value=1.0)
            H1 = st.number_input("H1 (m)", value=1.0)
            H2 = st.number_input("H2 (m)", value=1.0)
            H3 = st.number_input("H3 (m)", value=0.0)
            D = st.number_input("Diâmetro do tubulão D (m)", value=0.8, min_value=0.2)
            N_bases = st.number_input("Número de bases", value=1, min_value=1)
            H_total = st.number_input("Altura total estrutura+equip (m)", value=3.21)
            H_equip = st.number_input("Altura do equipamento (m)", value=0.0)
            L_est_equip = st.number_input("Largura proj. ao vento (m)", value=0.2)

        with col2:
            fck = st.number_input("fck (MPa)", value=25.0)
            cobrimento_arm_cm = st.number_input("Cobrimento armadura (cm)", value=4.0)
            Peso_Total = st.number_input("Peso total (estrutura+equip, kgf)", value=356.0)
            V_kmh = st.number_input("Velocidade do vento (km/h)", value=150.0)
            S1 = st.number_input("S1 (fator topográfico)", value=1.0)
            S2 = st.number_input("S2 (fator rugosidade)", value=0.88)
            S3 = st.number_input("S3 (fator estatístico)", value=1.1)
            Tcabo = st.number_input("Tração em um cabo (kgf)", value=0.0)
            Ncabos = st.number_input("Número de cabos", value=0, min_value=0)
            Angulo_tracao_graus = st.number_input("Ângulo da tração (graus)", value=0.0)

        with col3:
            H_tracionamento = st.number_input("Altura de tracionamento (m)", value=0.0)
            F_ext = st.number_input("Outras forças horizontais F_ext (kgf)", value=0.0)
            Solo = st.number_input("Peso específico natural do solo (kgf/m³)", value=1850.0)
            y_agua = st.number_input("Peso da água / empuxo (kgf/m³)", value=800.0)
            c_solo = st.number_input("Coesão do solo c (kgf/m²)", value=5000.0)
            ang_atrito = st.number_input("Ângulo de atrito interno (graus)", value=15.0)
            bitola_N1_mm = st.number_input("Bitola N1 (longitudinais, mm)", value=12.5)
            bitola_N2_mm = st.number_input("Bitola N2 (estribos, mm)", value=6.3)
            espac_N1_m = st.number_input("Espaçamento N1 (m)", value=0.20)
            espac_N2_m = st.number_input("Espaçamento N2 (m)", value=0.15)
            gamma_conc = st.number_input("Peso específico do concreto (kgf/m³)", value=2500.0)

        fa_grenoble = st.selectbox(
            "Fator fa (Método Grenoble)",
            options=[0.7, 0.9],
            index=1,
            help="fa=0,7 para areia, 0,9 para argila."
        )

        submitted = st.form_submit_button("Calcular Tubulão")

    if not submitted:
        st.info("Preencha os dados e clique em **Calcular Tubulão**.")
        return

    params = dict(
        NSPT=NSPT,
        H1=H1, H2=H2, H3=H3,
        D=D,
        N_bases=N_bases,
        H_total=H_total,
        H_equip=H_equip,
        L_est_equip=L_est_equip,
        fck=fck,
        cobrimento_arm_cm=cobrimento_arm_cm,
        Peso_Total=Peso_Total,
        V_kmh=V_kmh,
        S1=S1, S2=S2, S3=S3,
        Tcabo=Tcabo,
        Ncabos=Ncabos,
        Angulo_tracao_graus=Angulo_tracao_graus,
        H_tracionamento=H_tracionamento,
        F_ext=F_ext,
        Solo=Solo,
        y_agua=y_agua,
        c_solo=c_solo,
        ang_atrito=ang_atrito,
        bitola_N1_mm=bitola_N1_mm,
        bitola_N2_mm=bitola_N2_mm,
        espac_N1_m=espac_N1_m,
        espac_N2_m=espac_N2_m,
        fa_grenoble=fa_grenoble,
        gamma_conc=gamma_conc,
    )

    meta = dict(
        cliente=cliente,
        projeto=projeto,
        documento=documento,
        referencia=referencia,
    )

    res = calcula_tubulao_curto(params)

    st.markdown("### Resultados principais")

    colA, colB, colC = st.columns(3)
    with colA:
        st.metric("Tensão admissível (σ_adm)", f"{res['oadm']:.2f} kgf/cm²")
        st.metric("Volume de concreto", f"{res['Volume_concreto']:.3f} m³")
        st.metric("Peso do concreto", f"{res['Peso_concreto']:.1f} kgf")
    with colB:
        st.metric("fcd", f"{res['fcd']:.2f} kgf/cm²")
        st.metric("fct", f"{res['fct']:.2f} kgf/cm²")
        st.metric("tc", f"{res['tc']:.3f} kgf/cm²")
    with colC:
        st.metric("Mz", f"{res['M_z']:.2f} kgf·m")
        st.metric("M_max (Grenoble)", f"{res['M_max']:.2f} kgf·m")
        st.metric("FS Sulzberger", f"{res['FS_sulzberger']:.2f}")

    st.markdown("---")
    st.markdown("#### Verificações de segurança")

    cols_v1, cols_v2 = st.columns(2)
    with cols_v1:
        st.success("Cisalhamento: ATENDIDO" if res["verif_cisalhamento_ok"] else "Cisalhamento: NÃO ATENDIDO")
        st.success("Grenoble: ATENDIDO" if res["cond_grenoble_ok"] else "Grenoble: NÃO ATENDIDO")
        if res["FS_vertical_solo"] >= 1.0:
            st.success(f"Capacidade vertical do solo ATENDIDA (FS={res['FS_vertical_solo']:.2f})")
        else:
            st.error(f"Capacidade vertical do solo NÃO ATENDIDA (FS={res['FS_vertical_solo']:.2f})")

    with cols_v2:
        st.success("Sulzberger: ATENDIDO" if res["cond_sulzberger_ok"] else "Sulzberger: NÃO ATENDIDO")
        st.success("Cone (arrancamento): ATENDIDO" if res["cond_cone_ok"] else "Cone (arrancamento): NÃO ATENDIDO")
        st.info(f"Reações: Rx={res['F_x']:.2f} kgf, Ry={res['F_y']:.2f} kgf, Rz={res['Rz_vertical']:.2f} kgf")

    st.markdown("---")
    st.markdown("#### Armação do Tubulão (pré-dimensionamento)")

    texto_arm = (
        f"N1: {res['num_barras_N1']} barras φ{res['bitola_N1_mm']:.1f} mm "
        f"| As_total ≈ {res['As_total_N1_cm2']:.2f} cm²\n"
        f"N2: {res['num_estribos']} estribos φ{res['bitola_N2_mm']:.1f} mm "
        f"| As_total ≈ {res['As_N2_cm2']:.2f} cm²/m\n"
        f"Comprimento barra N1 ≈ {res['comprimento_N1_m']:.2f} m\n"
        f"Comprimento estribo ≈ {res['comprimento_N2_m']:.2f} m"
    )
    st.code(texto_arm, language="text")

    st.markdown("---")
    st.markdown("#### Insumos da fundação")

    col_ins1, col_ins2, col_ins3 = st.columns(3)
    with col_ins1:
        st.metric("Concreto", f"{res['Volume_concreto']:.3f} m³")
    with col_ins2:
        st.metric("Brita de fundo", f"{res['brita']:.3f} m³")
    with col_ins3:
        st.metric("Escavação", f"{res['escavacao']:.3f} m³")

    st.markdown("---")
    st.markdown("### Modelos 3D e distribuição de tensões")

    colg1, colg2 = st.columns(2)
    with colg1:
        st.caption("Modelo 3D do Tubulão")
        fig_tub = plot_tubulao_3d(D, res["H"])
        st.pyplot(fig_tub)
    with colg2:
        st.caption("Distribuição simplificada de tensões no solo")
        fig_tens = plot_tensoes_3d(res["oadm"], D)
        st.pyplot(fig_tens)

    st.markdown("---")
    st.markdown(
        f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} "
        f"por **BK Engenharia e Tecnologia**."
    )

    html_report = generate_html_report_tubulao(meta, params, res)
    st.download_button(
        label="Baixar relatório em HTML (Tubulão)",
        data=html_report.encode("utf-8"),
        file_name="relatorio_tubulao.html",
        mime="text/html",
    )


def aba_sapata_radier():
    st.subheader("Fundação em Sapata Isolada / Radier Simples")

    with st.expander("Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente (Sapata)", value="ENERGISA - ES", key="sap_cliente")
            projeto = st.text_input("Projeto (Sapata)", value="Subestação LAGARTOS II", key="sap_proj")
        with col2:
            documento = st.text_input("Documento (Sapata)", value="MC Fundação DJ 13,8kV", key="sap_doc")
            referencia = st.text_input("Referência (Sapata)", value="ESE-2LAG-209-047 - Relatório Sondagem", key="sap_ref")

    st.markdown("---")
    st.markdown("### Dados de entrada – Sapata Isolada / Radier (bloco único)")

    with st.form("form_sapata"):
        col1, col2, col3 = st.columns(3)

        with col1:
            Px = st.number_input("Px (m) – pedestal", value=2.0)
            Py = st.number_input("Py (m) – pedestal", value=2.0)
            Pz = st.number_input("Pz (m) – altura pedestal", value=0.2)
            Sx = st.number_input("Sx (m) – fundação (sapata/radier)", value=2.0)
            Sy = st.number_input("Sy (m) – fundação (sapata/radier)", value=2.0)
            Sz = st.number_input("Sz (m) – altura sapata", value=0.2)
            NSPT = st.number_input("SPT (NSPT - média dos últimos 30 cm)", value=6.0, min_value=1.0)

        with col2:
            H_total = st.number_input("Altura estrutura+equip (m)", value=1.94)
            L_est_equip = st.number_input("Largura proj. ao vento (m)", value=0.5)
            V_kmh = st.number_input("Velocidade do vento (km/h)", value=150.0)
            S1 = st.number_input("S1 (topografia)", value=1.0)
            S2 = st.number_input("S2 (rugosidade)", value=0.88)
            S3 = st.number_input("S3 (estatístico)", value=1.1)
            H_tracionamento = st.number_input("Altura de tracionamento (m)", value=0.0)
            Tcabo = st.number_input("Tração em cabos (kgf)", value=0.0)
            Ncabos = st.number_input("Número de cabos", value=0, min_value=0)
            Angulo_tracao = st.number_input("Ângulo dos cabos (graus)", value=0.0)

        with col3:
            F_ext = st.number_input("Outras forças horizontais F_ext (kgf)", value=0.0)
            fck = st.number_input("fck (MPa)", value=25.0)
            cobrimento_cm = st.number_input("Cobrimento armadura (cm)", value=4.0)
            Peso_Estrutura_Equip = st.number_input("Peso Estrutura+Equip (kgf)", value=856.0)
            gamma_conc = st.number_input("Peso específico do concreto (kgf/m³)", value=2500.0)
            Solo = st.number_input("Peso específico natural do solo (kgf/m³)", value=1850.0)
            y_agua = st.number_input("Peso da água / empuxo (kgf/m³)", value=800.0)

        submitted = st.form_submit_button("Calcular Sapata / Radier")

    if not submitted:
        st.info("Preencha os dados e clique em **Calcular Sapata / Radier**.")
        return

    params = dict(
        Px=Px, Py=Py, Pz=Pz,
        Sx=Sx, Sy=Sy, Sz=Sz,
        NSPT=NSPT,
        H_total=H_total,
        L_est_equip=L_est_equip,
        V_kmh=V_kmh,
        S1=S1, S2=S2, S3=S3,
        H_tracionamento=H_tracionamento,
        Tcabo=Tcabo,
        Ncabos=Ncabos,
        Angulo_tracao=Angulo_tracao,
        F_ext=F_ext,
        fck=fck,
        cobrimento_cm=cobrimento_cm,
        Peso_Estrutura_Equip=Peso_Estrutura_Equip,
        gamma_conc=gamma_conc,
        Solo=Solo,
        y_agua=y_agua,
    )

    meta = dict(
        cliente=cliente,
        projeto=projeto,
        documento=documento,
        referencia=referencia,
    )

    res = calcula_sapata(params)

    st.markdown("### Resultados principais")

    colA, colB, colC = st.columns(3)
    with colA:
        st.metric("σ_adm (solo)", f"{res['oadm']:.2f} kgf/cm²")
        st.metric("Volume de concreto", f"{res['Volume_concreto']:.3f} m³")
        st.metric("Peso do concreto", f"{res['Peso_concreto']:.1f} kgf")
    with colB:
        st.metric("Peso total", f"{res['Peso_Total']:.1f} kgf")
        st.metric("om (média)", f"{res['om']:.1f} kgf/m²")
        st.metric("omax", f"{res['omax']:.1f} kgf/m²")
    with colC:
        st.metric("FS vertical solo", f"{res['FS_vertical']:.2f}")
        st.metric("v cisalhamento", f"{res['v']:.3f} kgf/cm²")
        st.metric("H_sapata geom.", f"{res['Hsapata']:.3f} m")

    st.markdown("---")
    st.markdown("#### Verificações de segurança")

    c1, c2 = st.columns(2)
    with c1:
        st.success("Excentricidade ATENDIDA" if res["excentricidade_ok"] else "Excentricidade NÃO ATENDIDA")
        st.success("Tensão superior ATENDIDA" if res["tensao_sup_ok"] else "Tensão superior NÃO ATENDIDA")
        st.success("Tensão inferior ATENDIDA" if res["tensao_inf_ok"] else "Tensão inferior NÃO ATENDIDA")
        st.success("omax ≤ σ_adm ATENDIDA" if res["omax_ok"] else "omax ≤ σ_adm NÃO ATENDIDA")
    with c2:
        st.success("omin ≥ 0 ATENDIDA" if res["omin_ok"] else "omin ≥ 0 NÃO ATENDIDA")
        st.success("Cisalhamento v ≤ trd ATENDIDO" if res["cisalhamento_ok"] else "Cisalhamento NÃO ATENDIDO")
        st.success("Altura Sz ≥ H_sapata ATENDIDA" if res["altura_ok"] else "Altura Sz ≥ H_sapata NÃO ATENDIDA")
        st.info(f"FS_vertical_solo = {res['FS_vertical']:.2f}")

    st.markdown("---")
    st.markdown("#### Estimativa de armaduras (NBR 6118)")

    texto_arm = (
        f"As_x (necessária) ≈ {res['As_x']:.2f} cm²/m\n"
        f"As_y (necessária) ≈ {res['As_y']:.2f} cm²/m\n"
        f"As_mín_x ≈ {res['As_min_x']:.2f} cm²/m | As_mín_y ≈ {res['As_min_y']:.2f} cm²/m\n"
        f"As_máx ≈ {res['As_max']:.2f} cm²/m"
    )
    st.code(texto_arm, language="text")

    st.markdown("---")
    st.markdown("### Modelos 3D e distribuição de tensões")

    g1, g2 = st.columns(2)
    with g1:
        st.caption("Modelo 3D da Sapata")
        fig_sap = plot_sapata_3d(Px, Py, Pz, Sx, Sy, Sz)
        st.pyplot(fig_sap)
    with g2:
        st.caption("Distribuição de tensões na sapata")
        fig_sig = plot_tensoes_sapata(res)
        st.pyplot(fig_sig)

    st.markdown("---")
    st.markdown(
        f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} "
        f"por **BK Engenharia e Tecnologia**."
    )

    html_report = generate_html_report_sapata(meta, params, res)
    st.download_button(
        label="Baixar relatório em HTML (Sapata / Radier)",
        data=html_report.encode("utf-8"),
        file_name="relatorio_sapata.html",
        mime="text/html",
    )


def aba_sapata_corrida():
    st.subheader("Sapata Corrida / Radier Especial")

    with st.expander("Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente (Corrida/Radier)", value="ENERGISA - ES", key="corr_cliente")
            projeto = st.text_input("Projeto (Corrida/Radier)", value="Subestação LAGARTOS II", key="corr_proj")
        with col2:
            documento = st.text_input("Documento (Corrida/Radier)", value="MC Sapata Corrida / Radier Especial", key="corr_doc")
            referencia = st.text_input("Referência (Corrida/Radier)", value="ESE-2LAG-209-047 - Relatório Sondagem", key="corr_ref")

    st.markdown("---")

    tipo = st.selectbox(
        "Tipo de fundação a dimensionar",
        options=["Sapata Corrida (faixa de 1,0 m)", "Radier Especial (bloco de maior área)"],
        index=0,
    )

    meta = dict(
        cliente=cliente,
        projeto=projeto,
        documento=documento,
        referencia=referencia,
    )

    # SAPATA CORRIDA – modelada como faixa de 1,0 m
    if tipo.startswith("Sapata Corrida"):
        st.markdown("### Dados de entrada – Sapata Corrida (faixa de 1,0 m)")

        with st.form("form_sapata_corrida"):
            col1, col2, col3 = st.columns(3)

            with col1:
                B = st.number_input("B (m) – largura da sapata", value=1.20)
                Sz = st.number_input("Sz (m) – espessura da sapata", value=0.40)
                Px = st.number_input("Px (m) – largura da parede / viga", value=0.30)
                Pz = st.number_input("Pz (m) – altura do pedestal / viga", value=0.30)
                NSPT = st.number_input("SPT (NSPT - média dos últimos 30 cm)", value=6.0, min_value=1.0)

            with col2:
                carga_linear = st.number_input("Carga linear de cálculo (kgf/m)", value=500.0)
                fck = st.number_input("fck (MPa)", value=25.0)
                cobrimento_cm = st.number_input("Cobrimento armadura (cm)", value=4.0)
                gamma_conc = st.number_input("Peso específico do concreto (kgf/m³)", value=2500.0)
                Solo = st.number_input("Peso específico natural do solo (kgf/m³)", value=1850.0)
                y_agua = st.number_input("Peso da água / empuxo (kgf/m³)", value=800.0)

            with col3:
                H_total = st.number_input("Altura estrutura+equip (m)", value=0.0)
                L_est_equip = st.number_input("Largura proj. ao vento (m)", value=0.0)
                V_kmh = st.number_input("Velocidade do vento (km/h)", value=0.0)
                S1 = st.number_input("S1 (topografia)", value=1.0)
                S2 = st.number_input("S2 (rugosidade)", value=1.0)
                S3 = st.number_input("S3 (estatístico)", value=1.0)
                H_tracionamento = st.number_input("Altura de tracionamento (m)", value=0.0)
                Tcabo = st.number_input("Tração em cabos (kgf)", value=0.0)
                Ncabos = st.number_input("Número de cabos", value=0, min_value=0)
                Angulo_tracao = st.number_input("Ângulo dos cabos (graus)", value=0.0)
                F_ext = st.number_input("Outras forças horizontais F_ext (kgf)", value=0.0)

            submitted = st.form_submit_button("Calcular Sapata Corrida")

        if not submitted:
            st.info("Preencha os dados e clique em **Calcular Sapata Corrida**.")
            return

        # Faixa de 1,0 m
        Sx = B
        Sy = 1.0
        Sz_val = Sz
        Px_val = Px
        Py_val = 1.0
        Pz_val = Pz

        Peso_Estrutura_Equip = carga_linear  # kgf/m

        params = dict(
            Px=Px_val, Py=Py_val, Pz=Pz_val,
            Sx=Sx, Sy=Sy, Sz=Sz_val,
            NSPT=NSPT,
            H_total=H_total,
            L_est_equip=L_est_equip,
            V_kmh=V_kmh,
            S1=S1, S2=S2, S3=S3,
            H_tracionamento=H_tracionamento,
            Tcabo=Tcabo,
            Ncabos=Ncabos,
            Angulo_tracao=Angulo_tracao,
            F_ext=F_ext,
            fck=fck,
            cobrimento_cm=cobrimento_cm,
            Peso_Estrutura_Equip=Peso_Estrutura_Equip,
            gamma_conc=gamma_conc,
            Solo=Solo,
            y_agua=y_agua,
        )

        res = calcula_sapata(params)

        st.markdown("### Resultados principais (por metro de sapata corrida)")

        colA, colB, colC = st.columns(3)
        with colA:
            st.metric("σ_adm (solo)", f"{res['oadm']:.2f} kgf/cm²")
            st.metric("Volume de concreto (por m)", f"{res['Volume_concreto']:.3f} m³/m")
            st.metric("Peso do concreto (por m)", f"{res['Peso_concreto']:.1f} kgf/m")
        with colB:
            st.metric("Carga linear total (entrada)", f"{carga_linear:.1f} kgf/m")
            st.metric("om (média)", f"{res['om']:.1f} kgf/m²")
            st.metric("omax", f"{res['omax']:.1f} kgf/m²")
        with colC:
            st.metric("FS vertical solo", f"{res['FS_vertical']:.2f}")
            st.metric("v cisalhamento", f"{res['v']:.3f} kgf/cm²")
            st.metric("H_sapata geom.", f"{res['Hsapata']:.3f} m")

        st.markdown("---")
        st.markdown("#### Verificações de segurança")

        c1, c2 = st.columns(2)
        with c1:
            st.success("Excentricidade ATENDIDA" if res["excentricidade_ok"] else "Excentricidade NÃO ATENDIDA")
            st.success("Tensão superior ATENDIDA" if res["tensao_sup_ok"] else "Tensão superior NÃO ATENDIDA")
            st.success("Tensão inferior ATENDIDA" if res["tensao_inf_ok"] else "Tensão inferior NÃO ATENDIDA")
            st.success("omax ≤ σ_adm ATENDIDA" if res["omax_ok"] else "omax ≤ σ_adm NÃO ATENDIDA")
        with c2:
            st.success("omin ≥ 0 ATENDIDA" if res["omin_ok"] else "omin ≥ 0 NÃO ATENDIDA")
            st.success("Cisalhamento v ≤ trd ATENDIDO" if res["cisalhamento_ok"] else "Cisalhamento NÃO ATENDIDO")
            st.success("Altura Sz ≥ H_sapata ATENDIDA" if res["altura_ok"] else "Altura Sz ≥ H_sapata NÃO ATENDIDA")
            st.info(f"FS_vertical_solo = {res['FS_vertical']:.2f}")

        st.markdown("---")
        st.markdown("#### Estimativa de armaduras (por metro de sapata corrida)")

        texto_arm = (
            f"As_x (necessária) ≈ {res['As_x']:.2f} cm²/m\n"
            f"As_y (necessária) ≈ {res['As_y']:.2f} cm²/m\n"
            f"As_mín_x ≈ {res['As_min_x']:.2f} cm²/m | As_mín_y ≈ {res['As_min_y']:.2f} cm²/m\n"
            f"As_máx ≈ {res['As_max']:.2f} cm²/m"
        )
        st.code(texto_arm, language="text")

        st.markdown("---")
        st.markdown("### Modelo 3D e distribuição de tensões (faixa de 1,0 m)")

        g1, g2 = st.columns(2)
        with g1:
            st.caption("Modelo 3D da faixa de sapata corrida (1,0 m)")
            fig_sap = plot_sapata_3d(Px_val, Py_val, Pz_val, Sx, Sy, Sz_val)
            st.pyplot(fig_sap)
        with g2:
            st.caption("Distribuição de tensões na faixa da sapata")
            fig_sig = plot_tensoes_sapata(res)
            st.pyplot(fig_sig)

        st.markdown("---")
        st.markdown(
            f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} "
            f"por **BK Engenharia e Tecnologia**."
        )

        html_report = generate_html_report_sapata(meta, params, res)
        st.download_button(
            label="Baixar relatório em HTML (Sapata Corrida - por metro)",
            data=html_report.encode("utf-8"),
            file_name="relatorio_sapata_corrida.html",
            mime="text/html",
        )

    # RADIER ESPECIAL
    else:
        st.markdown("### Dados de entrada – Radier Especial (bloco de maior área)")

        with st.form("form_radier_especial"):
            col1, col2, col3 = st.columns(3)

            with col1:
                Sx = st.number_input("Sx (m) – dimensão 1 do radier", value=5.0)
                Sy = st.number_input("Sy (m) – dimensão 2 do radier", value=4.0)
                Sz = st.number_input("Sz (m) – espessura do radier", value=0.40)
                Px = st.number_input("Px (m) – largura equivalente da área carregada", value=2.0)
                Py = st.number_input("Py (m) – comprimento equivalente da área carregada", value=2.0)
                Pz = st.number_input("Pz (m) – altura do pedestal/mureta", value=0.30)
                NSPT = st.number_input("SPT (NSPT - média dos últimos 30 cm)", value=6.0, min_value=1.0)

            with col2:
                Peso_total_radier = st.number_input("Peso total atuando no radier (kgf)", value=5000.0)
                fck = st.number_input("fck (MPa)", value=25.0)
                cobrimento_cm = st.number_input("Cobrimento armadura (cm)", value=4.0)
                gamma_conc = st.number_input("Peso específico do concreto (kgf/m³)", value=2500.0)
                Solo = st.number_input("Peso específico natural do solo (kgf/m³)", value=1850.0)
                y_agua = st.number_input("Peso da água / empuxo (kgf/m³)", value=800.0)

            with col3:
                H_total = st.number_input("Altura estrutura+equip (m)", value=2.50)
                L_est_equip = st.number_input("Largura proj. ao vento (m)", value=3.0)
                V_kmh = st.number_input("Velocidade do vento (km/h)", value=150.0)
                S1 = st.number_input("S1 (topografia)", value=1.0)
                S2 = st.number_input("S2 (rugosidade)", value=0.88)
                S3 = st.number_input("S3 (estatístico)", value=1.1)
                H_tracionamento = st.number_input("Altura de tracionamento (m)", value=0.0)
                Tcabo = st.number_input("Tração em cabos (kgf)", value=0.0)
                Ncabos = st.number_input("Número de cabos", value=0, min_value=0)
                Angulo_tracao = st.number_input("Ângulo dos cabos (graus)", value=0.0)
                F_ext = st.number_input("Outras forças horizontais F_ext (kgf)", value=0.0)

            submitted = st.form_submit_button("Calcular Radier Especial")

        if not submitted:
            st.info("Preencha os dados e clique em **Calcular Radier Especial**.")
            return

        params = dict(
            Px=Px, Py=Py, Pz=Pz,
            Sx=Sx, Sy=Sy, Sz=Sz,
            NSPT=NSPT,
            H_total=H_total,
            L_est_equip=L_est_equip,
            V_kmh=V_kmh,
            S1=S1, S2=S2, S3=S3,
            H_tracionamento=H_tracionamento,
            Tcabo=Tcabo,
            Ncabos=Ncabos,
            Angulo_tracao=Angulo_tracao,
            F_ext=F_ext,
            fck=fck,
            cobrimento_cm=cobrimento_cm,
            Peso_Estrutura_Equip=Peso_total_radier,
            gamma_conc=gamma_conc,
            Solo=Solo,
            y_agua=y_agua,
        )

        res = calcula_sapata(params)

        st.markdown("### Resultados principais – Radier Especial")

        colA, colB, colC = st.columns(3)
        with colA:
            st.metric("σ_adm (solo)", f"{res['oadm']:.2f} kgf/cm²")
            st.metric("Volume de concreto", f"{res['Volume_concreto']:.3f} m³")
            st.metric("Peso do concreto", f"{res['Peso_concreto']:.1f} kgf")
        with colB:
            st.metric("Peso total (estrutura+concreto)", f"{res['Peso_Total']:.1f} kgf")
            st.metric("om (média)", f"{res['om']:.1f} kgf/m²")
            st.metric("omax", f"{res['omax']:.1f} kgf/m²")
        with colC:
            st.metric("FS vertical solo", f"{res['FS_vertical']:.2f}")
            st.metric("v cisalhamento", f"{res['v']:.3f} kgf/cm²")
            st.metric("H_sapata geom.", f"{res['Hsapata']:.3f} m")

        st.markdown("---")
        st.markdown("#### Verificações de segurança – Radier Especial")

        c1, c2 = st.columns(2)
        with c1:
            st.success("Excentricidade ATENDIDA" if res["excentricidade_ok"] else "Excentricidade NÃO ATENDIDA")
            st.success("Tensão superior ATENDIDA" if res["tensao_sup_ok"] else "Tensão superior NÃO ATENDIDA")
            st.success("Tensão inferior ATENDIDA" if res["tensao_inf_ok"] else "Tensão inferior NÃO ATENDIDA")
            st.success("omax ≤ σ_adm ATENDIDA" if res["omax_ok"] else "omax ≤ σ_adm NÃO ATENDIDA")
        with c2:
            st.success("omin ≥ 0 ATENDIDA" if res["omin_ok"] else "omin ≥ 0 NÃO ATENDIDA")
            st.success("Cisalhamento v ≤ trd ATENDIDO" if res["cisalhamento_ok"] else "Cisalhamento NÃO ATENDIDO")
            st.success("Altura Sz ≥ H_sapata ATENDIDA" if res["altura_ok"] else "Altura Sz ≥ H_sapata NÃO ATENDIDA")
            st.info(f"FS_vertical_solo = {res['FS_vertical']:.2f}")

        st.markdown("---")
        st.markdown("#### Estimativa de armaduras – Radier Especial")

        texto_arm = (
            f"As_x (necessária) ≈ {res['As_x']:.2f} cm²/m\n"
            f"As_y (necessária) ≈ {res['As_y']:.2f} cm²/m\n"
            f"As_mín_x ≈ {res['As_min_x']:.2f} cm²/m | As_mín_y ≈ {res['As_min_y']:.2f} cm²/m\n"
            f"As_máx ≈ {res['As_max']:.2f} cm²/m"
        )
        st.code(texto_arm, language="text")

        st.markdown("---")
        st.markdown("### Modelos 3D e distribuição de tensões – Radier Especial")

        g1, g2 = st.columns(2)
        with g1:
            st.caption("Modelo 3D do Radier Especial")
            fig_sap = plot_sapata_3d(Px, Py, Pz, Sx, Sy, Sz)
            st.pyplot(fig_sap)
        with g2:
            st.caption("Distribuição de tensões no radier")
            fig_sig = plot_tensoes_sapata(res)
            st.pyplot(fig_sig)

        st.markdown("---")
        st.markdown(
            f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} "
            f"por **BK Engenharia e Tecnologia**."
        )

        html_report = generate_html_report_sapata(meta, params, res)
        st.download_button(
            label="Baixar relatório em HTML (Radier Especial)",
            data=html_report.encode("utf-8"),
            file_name="relatorio_radier_especial.html",
            mime="text/html",
        )


def aba_base_transformador():
    st.subheader("Base e Bacia de Transformador Pesado")

    with st.expander("Informações gerais do projeto", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            cliente = st.text_input("Cliente (Trafo)", value="ENERGISA - ES", key="trafo_cliente")
            projeto = st.text_input("Projeto (Trafo)", value="Subestação LAGARTOS II", key="trafo_proj")
        with col2:
            documento = st.text_input("Documento (Trafo)", value="MC Base e Bacia Trafo 69/13,8kV", key="trafo_doc")
            referencia = st.text_input("Referência (Trafo)", value="ESE-2LAG-209-047 - Relatório Sondagem", key="trafo_ref")

    st.markdown("---")
    st.markdown("### Dados de entrada – Base e Bacia do Transformador")

    with st.form("form_base_trafo"):
        col1, col2, col3 = st.columns(3)

        with col1:
            Peso_transformador_tf = st.number_input("Peso do transformador (tf)", value=28.5)
            Volume_oleo_litros = st.number_input("Volume de óleo (L)", value=8000.0)
            sigma_adm_superficie = st.number_input("σ_adm superfície (kgf/cm²)", value=0.10)
            sigma_adm_profundidade = st.number_input("σ_adm profundidade (kgf/cm²)", value=1.00)
            profundidade_escavacao = st.number_input("Profundidade de escavação (m)", value=12.0)

        with col2:
            Densidade_brita_tf_m3 = st.number_input("Densidade da brita (tf/m³)", value=1.3)
            densidade_concreto_tf_m3 = st.number_input("Densidade do concreto (tf/m³)", value=2.5)
            L_radier_principal = st.number_input("Comprimento do radier (m)", value=6.15)
            W_radier_principal = st.number_input("Largura do radier (m)", value=6.70)
            H_radier_principal = st.number_input("Espessura do radier (m)", value=0.15)
            Comprimento_bacia = st.number_input("Comprimento da bacia (m)", value=6.15)
            Largura_bacia = st.number_input("Largura da bacia (m)", value=6.70)
            Altura_bacia = st.number_input("Altura da bacia (m)", value=0.40)

        with col3:
            L_pedestal = st.number_input("Comprimento pedestal (m)", value=4.70)
            W_pedestal = st.number_input("Largura pedestal (m)", value=0.60)
            H_pedestal = st.number_input("Altura pedestal (m)", value=0.40)
            espacamento_entre_pedestais = st.number_input("Espaçamento entre pedestais (m)", value=1.50)
            diametro_estaca = st.number_input("Diâmetro estaca (m)", value=0.80)
            profundidade_estaca = st.number_input("Profundidade estaca (m)", value=12.0)
            usar_blocos = st.checkbox("Usar blocos de coroamento nas estacas", value=True)

        submitted = st.form_submit_button("Calcular Base / Bacia")

    if not submitted:
        st.info("Preencha os dados e clique em **Calcular Base / Bacia**.")
        return

    params = dict(
        Peso_transformador_tf=Peso_transformador_tf,
        Volume_oleo_litros=Volume_oleo_litros,
        sigma_adm_superficie=sigma_adm_superficie,
        sigma_adm_profundidade=sigma_adm_profundidade,
        profundidade_escavacao=profundidade_escavacao,
        Densidade_brita_tf_m3=Densidade_brita_tf_m3,
        densidade_concreto_tf_m3=densidade_concreto_tf_m3,
        L_radier_principal=L_radier_principal,
        W_radier_principal=W_radier_principal,
        H_radier_principal=H_radier_principal,
        L_pedestal=L_pedestal,
        W_pedestal=W_pedestal,
        H_pedestal=H_pedestal,
        espacamento_entre_pedestais=espacamento_entre_pedestais,
        Comprimento_bacia=Comprimento_bacia,
        Largura_bacia=Largura_bacia,
        Altura_bacia=Altura_bacia,
        diametro_estaca=diametro_estaca,
        profundidade_estaca=profundidade_estaca,
        usar_blocos=usar_blocos,
    )

    meta = dict(
        cliente=cliente,
        projeto=projeto,
        documento=documento,
        referencia=referencia,
    )

    res = calcula_base_bacia_trafo(params)

    st.markdown("### Resultados principais")

    colA, colB, colC = st.columns(3)
    with colA:
        st.metric("Peso total (trafo+fundação+brita)", f"{res['Peso_total_tf']:.2f} tf")
        st.metric("σ_médio no solo", f"{res['sigma_medio_kgfcm2']:.3f} kgf/cm²")
        st.metric("σ_adm superfície", f"{res['sigma_adm_superficie']:.3f} kgf/cm²")
    with colB:
        st.metric("σ_max (pior caso)", f"{res['sigma_max_pior_kgfcm2']:.3f} kgf/cm²")
        st.metric("Tipo de fundação", res["tipo_fundacao"])
        st.metric("Número de estacas", f"{res['num_estacas']}")
    with colC:
        st.metric("Volume total de concreto", f"{res['Vol_total_concreto_m3']:.2f} m³")
        st.metric("Aço total estimado", f"{res['peso_total_aco_kg']:.1f} kg")
        st.metric("FS estacas (aprox.)", f"{res['FS_estacas']:.2f}" if res["usar_estacas"] else "—")

    st.markdown("---")
    st.markdown("#### Casos de carregamento e tensões na superfície")

    for i, c in enumerate(res["casos"], start=1):
        ok = c["status"] == "ATENDIDO"
        texto = (
            f"{c['descricao']} – M = {c['M_tf_m']:.2f} tf·m | "
            f"σ_max = {c['sigma_max_kgfcm2']:.3f} kgf/cm² → {c['status']}"
        )
        if ok:
            st.success(texto)
        else:
            st.error(texto)

    st.markdown("---")
    st.markdown("#### Verificação da bacia de contenção (NBR 13231)")

    colb1, colb2, colb3 = st.columns(3)
    with colb1:
        st.metric("Volume de óleo", f"{res['Volume_oleo_litros']:.1f} L")
    with colb2:
        st.metric("Volume requerido (20% do óleo)", f"{res['target_volume_m3']:.2f} m³")
    with colb3:
        st.metric("Volume útil da bacia (80%)", f"{res['Volume_util_bacia_m3']:.2f} m³")

    if res["bacia_atende"]:
        st.success("Bacia ATENDE à NBR 13231 para volume de contenção.")
    else:
        st.error("Bacia NÃO ATENDE à NBR 13231 – necessário aumentar dimensões ou altura útil.")

    st.markdown("---")
    st.markdown("### Gráficos – Base do Transformador")

    g1, g2 = st.columns(2)
    with g1:
        st.caption("Distribuição de tensões no solo (Caso 2)")
        fig_tens = plot_tensoes_radier_base_trafo(res)
        st.pyplot(fig_tens)
    with g2:
        st.caption("Arranjo das estacas sob o radier")
        fig_arr = plot_arranjo_estacas_base_trafo(res)
        st.pyplot(fig_arr)

    st.markdown("---")
    st.caption("Modelo 3D da fundação do transformador")
    fig_3d = plot_3d_fundacao_base_trafo(res)
    st.pyplot(fig_3d)

    if res["usar_estacas"] and res["num_estacas"] > 0:
        st.markdown("---")
        st.caption("Comparação de recalque estimado nas estacas (didático)")
        fig_rec = plot_recalque_estacas_base_trafo(res)
        st.pyplot(fig_rec)

    st.markdown("---")
    st.markdown(
        f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} "
        f"por **BK Engenharia e Tecnologia**."
    )

    html_report = generate_html_report_base_trafo(meta, params, res)
    st.download_button(
        label="Baixar relatório em HTML (Base / Bacia Trafo)",
        data=html_report.encode("utf-8"),
        file_name="relatorio_base_bacia_trafo.html",
        mime="text/html",
    )


def main():
    st.set_page_config(
        page_title="BK Engenharia - Cálculo de Fundações",
        page_icon="🧱",
        layout="wide"
    )

    st.title("Memória de Cálculo de Fundações")
    st.markdown(
        "> \"Desafiamos o impossível, inovamos a cada passo e entregamos soluções com compromisso e melhoria contínua, "
        "transformando seus desafios em resultados extraordinários.\""
    )
    st.markdown("---")

    tab1, tab2, tab3, tab4 = st.tabs([
        "Tubulão Curto",
        "Sapata / Radier",
        "Sapata Corrida / Especial",
        "Base / Bacia Transformador"
    ])

    with tab1:
        aba_tubulao_curto()
    with tab2:
        aba_sapata_radier()
    with tab3:
        aba_sapata_corrida()
    with tab4:
        aba_base_transformador()


if __name__ == "__main__":
    main()
