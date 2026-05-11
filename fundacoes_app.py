#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BK Fundações v3.0 — Cálculo de Fundações para Subestações Elétricas"""

import math, io, os, numpy as np
from datetime import datetime
import streamlit as st
import plotly.graph_objs as go
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from docx import Document
from docx.shared import Inches, Pt, RGBColor, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL, WD_TABLE_ALIGNMENT
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

# ── Paleta BK ────────────────────────────────────────────────────────────────
BK_BLUE="#1565C0"; BK_BLUE_LIGHT="#42A5F5"; BK_TEAL="#00897B"
BK_GREEN="#43A047"; BK_ORANGE="#FB8C00"; BK_RED="#E53935"
BK_PURPLE="#7B1FA2"; BK_GRAY="#546E7A"; BK_DARK="#0D1B2A"
PLOTLY_TEMPLATE="plotly_white"
MPA_TO_KGFCM2=10.1972; GAMMA_ACO=7850.0

BK_CSS="""
<style>
[data-testid="stSidebar"]{background:linear-gradient(180deg,#0D1B2A 0%,#1565C0 100%);}
[data-testid="stSidebar"] *{color:#E8EFF8 !important;}
[data-testid="stSidebar"] input{background:#1a3a6b !important;color:white !important;border:1px solid #42A5F5 !important;}
[data-testid="stSidebar"] label{color:#90CAF9 !important;font-size:0.78rem !important;}
[data-testid="stSidebar"] .sidebar-header{font-size:1.2rem;font-weight:700;color:#FFFFFF !important;padding:8px 0 4px;border-bottom:2px solid #42A5F5;margin-bottom:12px;}
.section-title{font-size:1.35rem;font-weight:700;color:#1565C0;border-left:5px solid #1565C0;padding:6px 12px;background:linear-gradient(90deg,#EEF4FF,#FFFFFF);border-radius:0 8px 8px 0;margin-bottom:18px;}
.form-group-title{font-size:0.85rem;font-weight:700;color:#1565C0;text-transform:uppercase;letter-spacing:0.05em;border-bottom:2px solid #E3F2FD;padding-bottom:4px;margin-bottom:10px;}
div[data-testid="stMetricValue"]{font-size:1.3rem !important;color:#1565C0;font-weight:700;}
div[data-testid="stDownloadButton"]>button{background:#1565C0;color:white;font-weight:600;border-radius:8px;padding:10px 20px;}
div[data-testid="stDownloadButton"]>button:hover{background:#0D47A1;}
.bk-footer{text-align:center;color:#94A3B8;font-size:11px;padding:16px 0 4px;border-top:1px solid #E2E8F0;margin-top:24px;}
</style>
"""

# ── Utilitários ──────────────────────────────────────────────────────────────
def area_barra_cm2(b): return math.pi*(b/10.0)**2/4.0
def peso_aco_kg(a,c): return a*1e-4*c*GAMMA_ACO
def _fig_layout(fig,h=400,title=None):
    fig.update_layout(template=PLOTLY_TEMPLATE,height=h,
        title=dict(text=title,font=dict(size=13,color=BK_DARK)) if title else None,
        font=dict(family="Arial",size=11,color=BK_DARK),
        paper_bgcolor="rgba(0,0,0,0)",plot_bgcolor="rgba(240,244,248,0.4)",
        margin=dict(l=40,r=20,t=45,b=35))
    return fig

# ═══════════════════════════════════════════════════════════════════════════════
# MÓDULO 1 — TUBULÃO CURTO  (NBR 6122:2022 + NBR 6118:2023)
# ═══════════════════════════════════════════════════════════════════════════════
def calcula_tubulao_curto(p):
    NSPT=p["NSPT"]; H1=p["H1"]; H2=p["H2"]; H3=p["H3"]; D=p["D"]
    N_bases=p["N_bases"]; H_total=p["H_total"]; H_equip=p["H_equip"]
    L_est=p["L_est_equip"]; fck=p["fck"]; cob=p["cobrimento_arm_cm"]
    Ptotal=p["Peso_Total"]; V_kmh=p["V_kmh"]; S1=p["S1"]; S2=p["S2"]; S3=p["S3"]
    Tcabo=p["Tcabo"]; Nc=p["Ncabos"]; ang_t=p["Angulo_tracao_graus"]; H_t=p["H_tracionamento"]
    F_ext=p["F_ext"]; Solo=p["Solo"]; y_agua=p["y_agua"]; c_solo=p["c_solo"]
    ang_at=p["ang_atrito"]; b1=p["bitola_N1_mm"]; b2=p["bitola_N2_mm"]
    e1=p["espac_N1_m"]; e2=p["espac_N2_m"]; fa=p["fa_grenoble"]; gc=p["gamma_conc"]
    oadm=NSPT/5.0; H=H1+H2+H3; raio=D/2.0
    Sfund=math.pi*raio**2; Pfund=2.0*math.pi*raio
    Vconc=Sfund*H; Hestr=H_total-H_equip; A_proj=H_total*L_est; Pconc=Vconc*gc
    fcd=(fck*MPA_TO_KGFCM2)/1.4
    fctm=0.3*fck**(2.0/3.0); fctk_inf=0.7*fctm; fct=fctk_inf*MPA_TO_KGFCM2
    fyd=(500.0*MPA_TO_KGFCM2)/1.15
    Vsd=1.4*Ptotal; A_cis_cm2=math.pi*(D*100.0)*(H*100.0)
    twd=Vsd/A_cis_cm2 if A_cis_cm2>0 else 0.0
    alpha_v=1.0-fck/250.0; tc=0.27*alpha_v*fcd; cis_ok=twd<=tc
    ys=Solo-y_agua; H_vento=H_total/2.0; V_ms=V_kmh/3.6
    vk=V_ms*S1*S2*S3; q=0.613*vk**2
    F_xv=(q*A_proj/max(N_bases,1))*0.101972; Mvento=H_vento*F_xv
    Tc_tot=(Tcabo*Nc)/max(N_bases,1)
    TcX=Tc_tot*math.cos(math.radians(ang_t)); TcY=Tc_tot*math.sin(math.radians(ang_t))
    McX=TcX*H_t; McY=TcY*H_t; Mfext=F_ext*H_total
    Mtot_y=Mvento+Mfext+McY; Mtot_x=McX
    Fx=Mtot_x/H_total if H_total else 0.0; Fy=Mtot_y/H_total if H_total else 0.0
    M_z=Fy*(H_vento/2.0)
    ang_r=math.radians(ang_at); Kp=(1+math.sin(ang_r))/(1-math.sin(ang_r))
    k=(Kp*ys+2.0*c_solo*math.sqrt(Kp))/D
    E=2.5e6; I=(math.pi/64.0)*D**4
    M_max=(k*H**4)/(8.0*E*I)+M_z
    Psu=(fa/10000.0)*math.pi*raio**2*c_solo+(k*H*math.pi*raio**2); cond_g=(Tc_tot+Fx)<Psu
    D_cm=D*100.0; Rd_v=oadm*math.pi*D_cm**2/4.0
    denom_s=Tc_tot+F_xv; FS_s=Rd_v/denom_s if denom_s>0 else float("inf"); cond_s=FS_s>=1.5
    V_solo=math.pi*raio**2*H; A_c=math.pi*D**2/4.0
    Ra=ys*V_solo+c_solo*A_c; cond_c=Ra>(Tc_tot+Fx)
    Rz=Ptotal+Pconc; cap_v=oadm*Sfund*10000.0; FS_v=cap_v/Rz if Rz>0 else float("inf")
    brita=Sfund*0.05; escav=Vconc+brita
    cob_m=cob/100.0; D_ef=D-2*cob_m; H_ef=H-2*cob_m
    ab1=area_barra_cm2(b1); ab2=area_barra_cm2(b2)
    M_sol=M_z*100.0; d_cm=H_ef*100.0; z_cm=max(0.9*d_cm,1.0)
    As_N1=M_sol/(fyd*z_cm) if fyd*z_cm>0 else 0.0
    circ=math.pi*D_ef; n1=max(3,int(circ/e1)) if e1>0 else 3
    As_tot1=n1*ab1; n2=max(2,int(H_ef/e2)) if e2>0 else 2
    cN2=math.pi*D_ef; cN1=H_ef+0.10; cN2m=cN2+0.30
    pN1=peso_aco_kg(n1*ab1,cN1); pN2=peso_aco_kg(n2*ab2,cN2m)
    lm={"concreto_m3":round(Vconc,3),"brita_m3":round(brita,3),"escavacao_m3":round(escav,3),
        "aco_N1_descricao":f"{n1}Ø{b1:.1f} c={cN1:.2f}m","aco_N1_kg":round(pN1,2),
        "aco_N2_descricao":f"{n2}Ø{b2:.1f} c={cN2m:.2f}m","aco_N2_kg":round(pN2,2),
        "aco_total_kg":round(pN1+pN2,2),"forma_m2":round(Pfund*H+2*Sfund,2)}
    return dict(oadm=oadm,H=H,Sfund=Sfund,Pfund=Pfund,Vconc=Vconc,Hestr=Hestr,A_proj=A_proj,
        fcd=fcd,fct=fct,fyd=fyd,twd=twd,tc=tc,cis_ok=cis_ok,H_vento=H_vento,
        V_ms=V_ms,vk=vk,q=q,F_xv=F_xv,Mvento=Mvento,Tc_tot=Tc_tot,TcX=TcX,TcY=TcY,
        McX=McX,McY=McY,Mfext=Mfext,Mtot_y=Mtot_y,Mtot_x=Mtot_x,Fx=Fx,Fy=Fy,M_z=M_z,
        ys=ys,Kp=Kp,k=k,E=E,I=I,M_max=M_max,Psu=Psu,cond_g=cond_g,FS_s=FS_s,cond_s=cond_s,
        Ra=Ra,cond_c=cond_c,Pconc=Pconc,Rz=Rz,cap_v=cap_v,FS_v=FS_v,D_ef=D_ef,H_ef=H_ef,
        b1=b1,b2=b2,n1=n1,As_tot1=As_tot1,n2=n2,As_N2=As_N2 if 'As_N2' in dir() else 0,
        cN1=cN1,cN2m=cN2m,lista_materiais=lm)

# ═══════════════════════════════════════════════════════════════════════════════
# MÓDULO 2 — SAPATA ISOLADA  (NBR 6118:2023 + NBR 6122:2022)
# ═══════════════════════════════════════════════════════════════════════════════
def calcula_sapata(p):
    Px=p["Px"]; Py=p["Py"]; Pz=p["Pz"]; Sx=p["Sx"]; Sy=p["Sy"]; Sz=p["Sz"]
    B=Sx; L=Sy; Abase=B*L; Vconc=Px*Py*Pz+Sx*Sy*Sz
    NSPT=p["NSPT"]; oadm=NSPT/5.0
    H_total=p["H_total"]; L_est=p["L_est_equip"]; A_vento=H_total*L_est
    V_kmh=p["V_kmh"]; S1=p["S1"]; S2=p["S2"]; S3=p["S3"]
    H_t=p["H_tracionamento"]; Tcabo=p["Tcabo"]; Nc=p["Ncabos"]
    ang_t=p["Angulo_tracao"]; F_ext=p["F_ext"]
    fck=p["fck"]; cob=p["cobrimento_cm"]; Peq=p["Peso_Estrutura_Equip"]; gc=p["gamma_conc"]
    Solo=p["Solo"]; y_agua=p["y_agua"]
    H_estr=H_total; H_vento=H_estr/2.0
    V_ms=V_kmh/3.6; vk=V_ms*S1*S2*S3; q=0.613*vk**2
    F_yv=q*A_vento*0.101972; Mvento=H_vento*F_yv
    Tc=Tcabo*Nc
    TcX=Tc*math.cos(math.radians(ang_t)); TcY=Tc*math.sin(math.radians(ang_t))
    McX=TcX*H_t; McY=TcY*H_t; Mfext=F_ext*H_estr
    Mtot_y=Mvento+Mfext+McY; Mtot_x=McX
    Fx=Mtot_x/H_estr if H_estr else 0.0; Fy=Mtot_y/H_estr if H_estr else 0.0
    fcd=(fck*MPA_TO_KGFCM2)/1.4
    fctm=0.3*fck**(2.0/3.0); fct=0.7*fctm*MPA_TO_KGFCM2; fyd=(500*MPA_TO_KGFCM2)/1.15
    Pconc=Vconc*gc; Ptot=Peq+Pconc
    e=Mtot_y/Ptot if Ptot else 0.0; e_lim=B/6.0; exc_ok=e<=e_lim
    sig_sup=(Ptot/Abase)+(6.0*Mtot_y)/(B*L**2)
    sig_inf=(Ptot/Abase)-(6.0*Mtot_y)/(B*L**2)
    s_sup_k=sig_sup/10000.0; s_inf_k=sig_inf/10000.0
    t_sup_ok=s_sup_k<=oadm; t_inf_ok=s_inf_k>=0.0
    om=Ptot/Abase; Wx=(B*L**2)/6.0; Wy=(L*B**2)/6.0
    sMx=Mtot_x/Wx if Wx else 0.0; sMy=Mtot_y/Wy if Wy else 0.0
    omax=om+sMx+sMy; omin=om-sMx-sMy; oadm_m2=oadm*10000.0
    cob_m=cob/100.0; d_v=max(Sz-cob_m-0.01,0.05)
    u_crit=2.0*(Px+Py)+2.0*math.pi*d_v
    alpha_v=1.0-fck/250.0; trd=0.27*alpha_v*fcd
    v=Ptot/(u_crit*d_v*10000.0) if u_crit*d_v>0 else 0.0; cis_ok=v<=trd
    Hmin=(Sx-Px)/(2.0*math.tan(math.radians(45.0))) if Sx>Px else 0.0; alt_ok=Sz>=Hmin
    cap_v=oadm*Abase*10000.0; FS_v=cap_v/Ptot if Ptot else float("inf")
    a_x=max((B-Px)/2.0,0.0); a_y=max((L-Py)/2.0,0.0)
    q_max=sig_sup if sig_sup>0 else om
    Mx_cm=q_max*a_x**2/2.0*100.0; My_cm=q_max*a_y**2/2.0*100.0
    d_x_cm=max((Sz-cob_m-0.005)*100.0,1.0); d_y_cm=d_x_cm
    def calc_As(M,d): return M/(0.85*d*fcd) if d*fcd>0 else 0.0
    As_x=calc_As(Mx_cm,d_x_cm); As_y=calc_As(My_cm,d_y_cm)
    bw=100.0; Asm_x=0.0015*bw*d_x_cm; Asm_y=0.0015*bw*d_y_cm
    Asad_x=max(As_x,Asm_x); Asad_y=max(As_y,Asm_y)
    pax=peso_aco_kg(Asad_x*L,Sx); pay=peso_aco_kg(Asad_y*B,Sy)
    forma=2*(B*L)+2*(B+L)*Sz+2*(Px+Py)*Pz
    lm={"concreto_m3":round(Vconc,3),"escavacao_m3":round(Abase*(Sz+0.05),3),
        "brita_m3":round(Abase*0.05,3),"aco_dir_x_cm2m":round(Asad_x,2),
        "aco_dir_y_cm2m":round(Asad_y,2),"aco_total_kg":round(pax+pay,2),"forma_m2":round(forma,2)}
    return dict(Px=Px,Py=Py,Pz=Pz,Sx=Sx,Sy=Sy,Sz=Sz,B=B,L=L,Abase=Abase,Vconc=Vconc,
        NSPT=NSPT,oadm=oadm,H_total=H_total,L_est=L_est,A_vento=A_vento,
        V_kmh=V_kmh,V_ms=V_ms,vk=vk,q=q,F_yv=F_yv,Mvento=Mvento,
        Tc=Tc,TcX=TcX,TcY=TcY,McX=McX,McY=McY,Mfext=Mfext,Mtot_y=Mtot_y,Mtot_x=Mtot_x,
        fcd=fcd,trd=trd,fct=fct,fyd=fyd,Pconc=Pconc,Peq=Peq,Ptot=Ptot,
        e=e,e_lim=e_lim,exc_ok=exc_ok,sig_sup=sig_sup,sig_inf=sig_inf,
        s_sup_k=s_sup_k,s_inf_k=s_inf_k,t_sup_ok=t_sup_ok,t_inf_ok=t_inf_ok,
        om=om,Wx=Wx,Wy=Wy,sMx=sMx,sMy=sMy,omax=omax,omin=omin,oadm_m2=oadm_m2,
        u=u_crit,v=v,cis_ok=cis_ok,Hmin=Hmin,alt_ok=alt_ok,cap_v=cap_v,FS_v=FS_v,
        As_x=As_x,As_y=As_y,Asm_x=Asm_x,Asm_y=Asm_y,Asad_x=Asad_x,Asad_y=Asad_y,
        Solo=Solo,y_agua=y_agua,lista_materiais=lm)

# ═══════════════════════════════════════════════════════════════════════════════
# MÓDULO 3 — SAPATA CORRIDA 2 PEDESTAIS  (com tracionamento — v3.0)
# ═══════════════════════════════════════════════════════════════════════════════
def calcula_sapata_corrida_duplo(p):
    Sx=p["Sx"]; Sy=p["Sy"]; Sz=p["Sz"]; Px=p["Px"]; Py=p["Py"]; Pz=p["Pz"]
    d_ee=p["d_eixo_eixo"]; NSPT=p["NSPT"]; oadm=NSPT/5.0; sadm=oadm*10000.0
    fck=p["fck"]; cob=p["cobrimento_cm"]; gc=p["gamma_conc"]
    H_estr=p["H_estrutura"]; A_vento=p["A_vento"]
    V_kmh=p["V_kmh"]; S1=p["S1"]; S2=p["S2"]; S3=p["S3"]
    Nbases=max(p["Nbases"],1); Peq=p["Peso_equip"]
    Tcabo=p.get("Tcabo",0.0); Nc=p.get("Ncabos",0)
    ang_t=p.get("Angulo_tracao_graus",0.0); H_t=p.get("H_tracionamento",0.0)
    Vs=Sx*Sy*Sz; Vp=2.0*Px*Py*Pz; Vtot=Vs+Vp
    psa=Vs*gc; ppa=Vp*gc; pconc=psa+ppa; Ptot=pconc+Peq
    V_ms=V_kmh/3.6; vk=V_ms*S1*S2*S3; q=0.613*vk**2
    F_xv=(q*A_vento/Nbases)*0.101972; Mvento=(H_estr/2.0)*F_xv
    Tc_tot=(Tcabo*Nc)/max(Nbases,1)
    TcX=Tc_tot*math.cos(math.radians(ang_t)); TcY=Tc_tot*math.sin(math.radians(ang_t))
    McX=TcX*H_t; McY=TcY*H_t
    Mtot=Mvento+McY; Fhoriz=F_xv+TcX
    Abase=Sx*Sy; o_med=Ptot/Abase
    Wx=(Sx*Sy**2)/6.0; Wy=(Sy*Sx**2)/6.0
    sMy=Mtot/Wy if Wy else 0.0; smax=o_med+sMy; smin=o_med-sMy
    e=Mtot/Ptot if Ptot else 0.0; e_lim=Sx/6.0
    exc_ok=e<=e_lim; tmax_ok=smax<=sadm; tmin_ok=smin>=0.0
    fcd=(fck*MPA_TO_KGFCM2)/1.4; alpha_v=1.0-fck/250.0; trd=0.27*alpha_v*fcd
    cob_m=cob/100.0; d_v=max(Sz-cob_m-0.01,0.05)
    u=2.0*(Px+Py)+2.0*math.pi*d_v; u_tot=2.0*u
    v=Ptot/(u_tot*d_v*10000.0) if u_tot*d_v>0 else 0.0; cis_ok=v<=trd
    Hmin=(Sx-Px)/2.0 if Sx>Px else 0.0; alt_ok=Sz>=Hmin
    fyd=(500*MPA_TO_KGFCM2)/1.15; d_util=max((Sz-cob_m-0.005)*100.0,1.0)
    ax=max((Sx-Px)/2.0,0.0); ay=max((Sy-2*Py)/2.0,0.0)
    q_dim=smax if smax>0 else o_med
    Mx_cm=q_dim*ax**2/2.0*100.0; My_cm=q_dim*ay**2/2.0*100.0
    Asx=Mx_cm/(0.85*d_util*fcd) if d_util*fcd>0 else 0.0
    Asy=My_cm/(0.85*d_util*fcd) if d_util*fcd>0 else 0.0
    Asm=0.0015*100.0*d_util
    Asad_x=max(Asx,Asm); Asad_y=max(Asy,Asm)
    paco=(peso_aco_kg(Asad_x*Sy,Sx)+peso_aco_kg(Asad_y*Sx,Sy))
    x_g,y_g=np.meshgrid(np.linspace(0,Sx,30),np.linspace(0,Sy,30))
    Iy_y=(Sx*Sy**3)/12.0 if Sy>0 else 1.0
    sg=o_med+(Mtot*(y_g-Sy/2.0)/Iy_y)
    forma=2*(Sx*Sy)+2*(Sx+Sy)*Sz+2*2*(Px+Py)*Pz
    lm={"concreto_m3":round(Vtot,3),"escavacao_m3":round(Abase*(Sz+0.05),3),
        "brita_m3":round(Abase*0.05,3),"aco_dir_x_cm2m":round(Asad_x,2),
        "aco_dir_y_cm2m":round(Asad_y,2),"aco_total_kg":round(paco,2),"forma_m2":round(forma,2)}
    return dict(Sx=Sx,Sy=Sy,Sz=Sz,Px=Px,Py=Py,Pz=Pz,d_ee=d_ee,NSPT=NSPT,fck=fck,cob=cob,
        gc=gc,H_estr=H_estr,A_vento=A_vento,V_kmh=V_kmh,S1=S1,S2=S2,S3=S3,
        Nbases=Nbases,Peq=Peq,Tcabo=Tcabo,Nc=Nc,ang_t=ang_t,H_t=H_t,
        Tc_tot=Tc_tot,TcX=TcX,TcY=TcY,McX=McX,McY=McY,
        Vs=Vs,Vp=Vp,Vtot=Vtot,psa=psa,ppa=ppa,pconc=pconc,Ptot=Ptot,
        oadm=oadm,sadm=sadm,Abase=Abase,o_med=o_med,Wx=Wx,Wy=Wy,
        sMy=sMy,smax=smax,smin=smin,e=e,e_lim=e_lim,
        exc_ok=exc_ok,tmax_ok=tmax_ok,tmin_ok=tmin_ok,
        V_ms=V_ms,vk=vk,q=q,F_xv=F_xv,Mvento=Mvento,Mtot=Mtot,Fhoriz=Fhoriz,
        fcd=fcd,trd=trd,d_v=d_v,u=u_tot,v=v,cis_ok=cis_ok,Hmin=Hmin,alt_ok=alt_ok,
        Asx=Asx,Asy=Asy,Asm=Asm,Asad_x=Asad_x,Asad_y=Asad_y,
        x_grid=x_g,y_grid=y_g,sigma_grid=sg,lista_materiais=lm)

# ═══════════════════════════════════════════════════════════════════════════════
# MÓDULO 4 — BASE / BACIA TRANSFORMADOR  (NBR 13231:2015)
# ═══════════════════════════════════════════════════════════════════════════════
def calcula_base_bacia_trafo(p):
    Ptr=p["Peso_transformador_tf"]; Voleo=p["Volume_oleo_litros"]
    sadm_s=p["sigma_adm_superficie"]; sadm_p=p["sigma_adm_profundidade"]
    prof=p["profundidade_escavacao"]; rho_b=p["Densidade_brita_tf_m3"]; rho_c=p["densidade_concreto_tf_m3"]
    Lr=p["L_radier_principal"]; Wr=p["W_radier_principal"]; Hr=p["H_radier_principal"]
    Lp=p["L_pedestal"]; Wp=p["W_pedestal"]; Hp=p["H_pedestal"]; esp=p["espacamento_entre_pedestais"]
    Cb=p["Comprimento_bacia"]; Lb=p["Largura_bacia"]; Ab=p["Altura_bacia"]
    de=p["diametro_estaca"]; pe=p["profundidade_estaca"]; ub=p["usar_blocos"]
    Ar=Lr*Wr; Ar_cm2=Ar*10000.0; Ap=Lp*Wp
    Vr=Ar*Hr; Vpd=2.0*Ap*Hp; Vc=Vr+Vpd
    Pr=Vr*rho_c; Ppd=Vpd*rho_c; Pfund=Pr+Ppd
    Pbrita=Ar*0.05*rho_b; Ptot=Ptr+Pfund+Pbrita
    sm=(Ptot*1000.0)/Ar_cm2
    casos=[]
    M1=2.25*Ptr/2.0; casos.append({"descricao":"Caso 1 – Curto-circuito","M_tf_m":M1})
    M2=1.25*Ptr/2.0; casos.append({"descricao":"Caso 2 – Sismo/vento","M_tf_m":M2})
    M3=Ptr+Pfund*0.8; casos.append({"descricao":"Caso 3 – Evento extremo","M_tf_m":M3})
    W_res=Wr*Lr**2/6.0
    for c in casos:
        M=c["M_tf_m"]; s_tf=(Ptot/Ar)+(M/W_res); s_kgf=s_tf*1000.0/10000.0
        c["sigma_max_kgfcm2"]=s_kgf; c["status"]="ATENDIDO" if s_kgf<=sadm_s else "EXCEDIDO"
    smax_p=max(c["sigma_max_kgfcm2"] for c in casos)
    usar_e=any(c["status"]=="EXCEDIDO" for c in casos)
    ne=nc=nl=0; cap_e=cp_e=FS_e=pa_e=Vbl=Pbl=pabl=0.0
    if usar_e:
        ae=math.pi*(de/2.0)**2; cap_e=sadm_p*10000.0*ae*16.5
        ctot=Ptot*1000.0; ne=math.ceil(ctot*1.4/cap_e)
        if ne%2!=0: ne+=1; nc=2; nl=math.ceil(ne/nc); ne=nc*nl
        cp_e=ctot/ne; FS_e=cap_e/cp_e if cp_e>0 else 0.0
        aa_e=0.008*math.pi*(de*100.0)**2/4.0; pa_e=(aa_e*1e-4*pe*GAMMA_ACO)*ne
        if ub:
            hb=0.50; wb=de+0.30; cb=de+0.30; vb1=cb*wb*hb
            Pbl=vb1*rho_c*ne; aa_bl=0.0015*wb*100.0*hb*100.0
            pabl=(aa_bl*1e-4*cb*GAMMA_ACO)*ne; Vbl=vb1*ne; Vc+=Vbl
    Ab_area=Cb*Lb; Vu=Ab_area*Ab*0.80
    target_nbr=1.10*Voleo/1000.0; target_20=0.20*Voleo/1000.0; bacia_ok=Vu>=target_nbr
    aa_rad=0.0015*(Lr*100.0)*(Hr*100.0); pa_rad=aa_rad*1e-4*Wr*GAMMA_ACO*2
    aa_ped=0.0020*(Lp*100.0)*(Hp*100.0); pa_ped=aa_ped*1e-4*Wp*GAMMA_ACO*2*2
    pa_tot=pa_rad+pa_ped+pa_e+pabl
    return dict(Ptr=Ptr,Voleo=Voleo,sadm_s=sadm_s,sadm_p=sadm_p,prof=prof,
        Lr=Lr,Wr=Wr,Hr=Hr,Lp=Lp,Wp=Wp,Hp=Hp,esp=esp,Ar=Ar,Ar_cm2=Ar_cm2,
        Vr=Vr,Vpd=Vpd,Vc=Vc,Pr=Pr,Ppd=Ppd,Pfund=Pfund,Pbrita=Pbrita,Ptot=Ptot,
        sigma_medio=sm,casos=casos,W_res=W_res,smax_p=smax_p,usar_e=usar_e,
        ne=ne,nc=nc,nl=nl,cap_e=cap_e,cp_e=cp_e,FS_e=FS_e,pa_e=pa_e,
        Vbl=Vbl,Pbl=Pbl,pabl=pabl,tipo="Estacas" if usar_e else "Direta",
        Ab_area=Ab_area,Vu=Vu,target_nbr=target_nbr,target_20=target_20,bacia_ok=bacia_ok,
        Cb=Cb,Lb=Lb,Ab=Ab,de=de,pe=pe,pa_rad=pa_rad,pa_ped=pa_ped,pa_tot=pa_tot)


# ═══════════════════════════════════════════════════════════════════════════════
# GRÁFICOS PLOTLY
# ═══════════════════════════════════════════════════════════════════════════════
def plot_tubulao_3d(D, H):
    theta=np.linspace(0,2*np.pi,40); zz=np.linspace(0,H,20)
    T,Z=np.meshgrid(theta,zz); X=D/2*np.cos(T); Y=D/2*np.sin(T)
    fig=go.Figure(go.Surface(x=X,y=Y,z=Z,colorscale=[[0,"#1565C0"],[1,"#42A5F5"]],
        opacity=0.7,showscale=False))
    _fig_layout(fig,500,f"Tubulão Curto — Ø{D:.2f}m × H{H:.2f}m")
    fig.update_layout(scene=dict(xaxis_title="X(m)",yaxis_title="Y(m)",zaxis_title="Z(m)"))
    return fig

def plot_tensoes_tubulao(oadm, D):
    theta=np.linspace(0,2*np.pi,100)
    x=np.cos(theta)*(D/2); y=np.sin(theta)*(D/2)
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=x,y=y,fill="toself",fillcolor="rgba(21,101,192,0.2)",
        line=dict(color=BK_BLUE,width=2),name=f"σ_adm={oadm:.2f} kgf/cm²"))
    fig.add_trace(go.Scatter(x=[0],y=[0],mode="markers",
        marker=dict(size=8,color=BK_RED),name="Centro"))
    _fig_layout(fig,350,"Distribuição Tensão — Seção Transversal")
    fig.update_layout(xaxis_title="X (m)",yaxis_title="Y (m)",
        xaxis=dict(scaleanchor="y"))
    return fig

def plot_sapata_tensoes(res):
    Sx=res["Sx"]; Sy=res["Sy"]; smax=res["s_sup_k"]; smin=res["s_inf_k"]
    if abs(smax-smin)<1e-6: smin=smax*0.8
    x=np.linspace(0,Sx,50); sig=np.linspace(smin,smax,50)
    fig=go.Figure()
    fig.add_trace(go.Scatter(x=x,y=sig,fill="toself",fillcolor="rgba(21,101,192,0.15)",
        line=dict(color=BK_BLUE,width=2),name="Tensão (kgf/cm²)"))
    fig.add_hline(y=res["oadm"],line=dict(color=BK_RED,dash="dash",width=2),
        annotation_text=f"σ_adm={res['oadm']:.2f}")
    _fig_layout(fig,350,"Distribuição de Tensões no Solo")
    fig.update_layout(xaxis_title="Posição (m)",yaxis_title="Tensão (kgf/cm²)")
    return fig

def plot_sapata_corrida_tensoes(res):
    x=res["x_grid"][0]; sg=res["sigma_grid"]
    fig=go.Figure(go.Heatmap(x=x,y=np.linspace(0,res["Sy"],sg.shape[0]),z=sg/10000.0,
        colorscale="Blues",colorbar=dict(title="kgf/cm²")))
    fig.add_hline(y=res["Sy"]/2,line=dict(color="white",dash="dash"))
    _fig_layout(fig,380,"Mapa de Tensões — Sapata Corrida")
    fig.update_layout(xaxis_title="Comprimento Sx (m)",yaxis_title="Largura Sy (m)")
    return fig

def plot_tensoes_radier_trafo(res):
    casos=[c["descricao"].split("–")[-1].strip() for c in res["casos"]]
    vals=[c["sigma_max_kgfcm2"] for c in res["casos"]]
    cores=[BK_GREEN if c["status"]=="ATENDIDO" else BK_RED for c in res["casos"]]
    fig=go.Figure(go.Bar(x=casos,y=vals,marker_color=cores,text=[f"{v:.3f}" for v in vals],
        textposition="outside"))
    fig.add_hline(y=res["sadm_s"],line=dict(color=BK_RED,dash="dash",width=2),
        annotation_text=f"σ_adm={res['sadm_s']:.2f}")
    _fig_layout(fig,360,"Tensão Máxima por Caso de Carregamento (kgf/cm²)")
    fig.update_layout(xaxis_title="Caso",yaxis_title="σ_max (kgf/cm²)")
    return fig

def plot_arranjo_estacas(res):
    Lr=res["Lr"]; Wr=res["Wr"]; ne=res["ne"]; nl=res["nl"]; nc=res["nc"]
    fig=go.Figure()
    fig.add_shape(type="rect",x0=0,y0=0,x1=Lr,y1=Wr,
        line=dict(color=BK_BLUE,width=2),fillcolor="rgba(21,101,192,0.1)")
    if res["usar_e"] and ne>0:
        ex=np.linspace(Lr/(nl+1),Lr*nl/(nl+1),nl)
        ey=np.linspace(Wr/(nc+1),Wr*nc/(nc+1),nc)
        X,Y=np.meshgrid(ex,ey)
        fig.add_trace(go.Scatter(x=X.flatten(),y=Y.flatten(),mode="markers+text",
            marker=dict(size=14,color=BK_BLUE),
            text=[f"E{i+1}" for i in range(ne)],textposition="top center",name="Estacas"))
    _fig_layout(fig,350,f"Arranjo — {'%d estacas'%ne if ne else 'Fundação Direta'}")
    fig.update_layout(xaxis_title="Comprimento (m)",yaxis_title="Largura (m)",
        xaxis=dict(scaleanchor="y"))
    return fig


# ═══════════════════════════════════════════════════════════════════════════════
# GERADOR DE RELATÓRIO WORD — PADRÃO BK ENGENHARIA
# ═══════════════════════════════════════════════════════════════════════════════
def _rgb(hex_str):
    h=hex_str.lstrip("#")
    return RGBColor(int(h[0:2],16),int(h[2:4],16),int(h[4:6],16))

def _set_cell_bg(cell, hex_color):
    """Define cor de fundo da célula DOCX."""
    tc=cell._tc; tcPr=tc.get_or_add_tcPr()
    shd=OxmlElement("w:shd")
    shd.set(qn("w:val"),"clear"); shd.set(qn("w:color"),"auto")
    shd.set(qn("w:fill"),hex_color.lstrip("#")); tcPr.append(shd)

def _cell_text(cell, text, bold=False, color=None, size=10, align=None):
    p=cell.paragraphs[0]; p.clear()
    if align: p.alignment=align
    run=p.add_run(str(text)); run.bold=bold; run.font.size=Pt(size)
    if color: run.font.color.rgb=_rgb(color)

def _bk_header_doc(doc, titulo, meta):
    """Adiciona cabeçalho padrão BK ao documento Word."""
    # Linha de topo
    p=doc.add_paragraph()
    p.alignment=WD_ALIGN_PARAGRAPH.LEFT
    run=p.add_run("BK Engenharia  ·  "+titulo)
    run.bold=True; run.font.size=Pt(9); run.font.color.rgb=_rgb(BK_GRAY)
    p.paragraph_format.space_after=Pt(2)

    # Título principal
    p2=doc.add_paragraph()
    p2.alignment=WD_ALIGN_PARAGRAPH.LEFT
    r2=p2.add_run("MEMÓRIA DE CÁLCULO"); r2.bold=True; r2.font.size=Pt(18)
    r2.font.color.rgb=_rgb(BK_DARK); p2.paragraph_format.space_after=Pt(2)
    p3=doc.add_paragraph()
    r3=p3.add_run(titulo.upper()); r3.bold=True; r3.font.size=Pt(14)
    r3.font.color.rgb=_rgb(BK_BLUE); p3.paragraph_format.space_after=Pt(4)

    # Linha azul separadora
    p_sep=doc.add_paragraph(); p_sep.paragraph_format.space_after=Pt(8)
    p_sep.paragraph_format.border_bottom=None
    pPr=p_sep._p.get_or_add_pPr()
    pBdr=OxmlElement("w:pBdr"); bot=OxmlElement("w:bottom")
    bot.set(qn("w:val"),"single"); bot.set(qn("w:sz"),"12")
    bot.set(qn("w:space"),"1"); bot.set(qn("w:color"),"1565C0")
    pBdr.append(bot); pPr.append(pBdr)

    # Tabela de identificação
    tbl=doc.add_table(rows=7,cols=2); tbl.style="Table Grid"
    tbl.alignment=WD_TABLE_ALIGNMENT.LEFT
    w=tbl.columns[0].width
    campos=[
        ("  Cliente",meta.get("cliente","—")),
        ("  Projeto",meta.get("projeto","—")),
        ("  Nº do documento",meta.get("documento","—")),
        ("  Referência/Revisão",meta.get("referencia","—")),
        ("  Data do cálculo",datetime.now().strftime("%d/%m/%Y")),
        ("  Responsável técnico","Engenheiro BK"),
        ("  Normas de referência","NBR 6122:2022 | NBR 6118:2023 | NBR 6123:1988"),
    ]
    for i,(k,v) in enumerate(campos):
        row=tbl.rows[i]; row.cells[0].width=Cm(5); row.cells[1].width=Cm(11)
        _set_cell_bg(row.cells[0],"1565C0")
        _cell_text(row.cells[0],k,bold=True,color="#FFFFFF",size=9)
        _cell_text(row.cells[1],v,size=9)
    doc.add_paragraph().paragraph_format.space_after=Pt(6)

def _bk_secao(doc, num, titulo):
    """Seção numerada no estilo BK."""
    p=doc.add_paragraph(); p.paragraph_format.space_before=Pt(12); p.paragraph_format.space_after=Pt(4)
    r=p.add_run(f"{num}. {titulo}"); r.bold=True; r.font.size=Pt(13); r.font.color.rgb=_rgb(BK_BLUE)
    pPr=p._p.get_or_add_pPr(); pBdr=OxmlElement("w:pBdr"); bot=OxmlElement("w:bottom")
    bot.set(qn("w:val"),"single"); bot.set(qn("w:sz"),"6")
    bot.set(qn("w:space"),"1"); bot.set(qn("w:color"),"42A5F5")
    pBdr.append(bot); pPr.append(pBdr)

def _bk_subsecao(doc, titulo):
    p=doc.add_paragraph(); p.paragraph_format.space_before=Pt(8); p.paragraph_format.space_after=Pt(2)
    r=p.add_run(titulo); r.bold=True; r.font.size=Pt(11); r.font.color.rgb=_rgb(BK_DARK)

def _bk_tabela(doc, headers, rows, col_widths=None):
    """Tabela BK com cabeçalho azul."""
    n_cols=len(headers)
    tbl=doc.add_table(rows=len(rows)+1,cols=n_cols); tbl.style="Table Grid"
    tbl.alignment=WD_TABLE_ALIGNMENT.LEFT
    # Cabeçalho
    hrow=tbl.rows[0]
    for i,h in enumerate(headers):
        _set_cell_bg(hrow.cells[i],"1565C0")
        _cell_text(hrow.cells[i],h,bold=True,color="#FFFFFF",size=9,
                   align=WD_ALIGN_PARAGRAPH.CENTER)
        if col_widths: hrow.cells[i].width=Cm(col_widths[i])
    # Dados
    for ri,row_data in enumerate(rows):
        bg="F8FAFC" if ri%2==0 else "FFFFFF"
        for ci,val in enumerate(row_data):
            cell=tbl.rows[ri+1].cells[ci]
            _set_cell_bg(cell,bg)
            is_ok=str(val) in ("✅ ATENDE","✅ OK"); is_nok=str(val) in ("❌ NÃO ATENDE","❌ FALHA")
            clr=BK_GREEN if is_ok else (BK_RED if is_nok else None)
            _cell_text(cell,val,bold=(is_ok or is_nok),color=clr,size=9)
    doc.add_paragraph().paragraph_format.space_after=Pt(4)

def _bk_formula(doc, formula):
    p=doc.add_paragraph(); p.paragraph_format.left_indent=Cm(1)
    p.paragraph_format.space_before=Pt(3); p.paragraph_format.space_after=Pt(3)
    r=p.add_run(formula); r.italic=True; r.font.size=Pt(10); r.font.color.rgb=_rgb(BK_DARK)

def _bk_nota(doc, texto):
    p=doc.add_paragraph(); p.paragraph_format.left_indent=Cm(0.5)
    r=p.add_run("⚠  Nota: "+texto); r.font.size=Pt(8.5); r.font.color.rgb=_rgb(BK_GRAY); r.italic=True

def _bk_fig_mpl(fig_mpl, doc, caption=None, w_inches=5.5):
    """Salva figura matplotlib e insere no Word."""
    buf=io.BytesIO(); fig_mpl.savefig(buf,format="png",dpi=150,bbox_inches="tight"); buf.seek(0)
    doc.add_picture(buf,width=Inches(w_inches))
    if caption:
        p=doc.paragraphs[-1]; p.alignment=WD_ALIGN_PARAGRAPH.CENTER
        pc=doc.add_paragraph(); pc.alignment=WD_ALIGN_PARAGRAPH.CENTER
        r=pc.add_run(caption); r.font.size=Pt(8.5); r.italic=True; r.font.color.rgb=_rgb(BK_GRAY)
    plt.close(fig_mpl); doc.add_paragraph().paragraph_format.space_after=Pt(4)

def _bk_rodape(doc):
    p=doc.add_paragraph(); p.paragraph_format.space_before=Pt(16)
    pPr=p._p.get_or_add_pPr(); pBdr=OxmlElement("w:pBdr"); top=OxmlElement("w:top")
    top.set(qn("w:val"),"single"); top.set(qn("w:sz"),"6")
    top.set(qn("w:space"),"1"); top.set(qn("w:color"),"1565C0"); pBdr.append(top); pPr.append(pBdr)
    r=p.add_run(f"Relatório gerado por BK Engenharia e Tecnologia — BK Fundações v3.0 — {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    r.font.size=Pt(8); r.font.color.rgb=_rgb(BK_GRAY); r.italic=True
    p.alignment=WD_ALIGN_PARAGRAPH.CENTER

def _mpl_tensoes_solo(labels, valores, oadm, titulo):
    fig,ax=plt.subplots(figsize=(6,3.2)); colors=["#43A047" if v<=oadm else "#E53935" for v in valores]
    bars=ax.bar(labels,valores,color=colors,edgecolor="white",linewidth=1.5)
    ax.axhline(oadm,color="#E53935",linewidth=2,linestyle="--",label=f"σ_adm = {oadm:.3f} kgf/cm²")
    for bar,v in zip(bars,valores): ax.text(bar.get_x()+bar.get_width()/2,v+0.002,f"{v:.3f}",ha="center",va="bottom",fontsize=9,fontweight="bold")
    ax.set_ylabel("kgf/cm²",fontsize=9); ax.set_title(titulo,fontsize=10,fontweight="bold",color="#1565C0")
    ax.legend(fontsize=8); ax.grid(axis="y",alpha=0.3); fig.tight_layout(); return fig

def _mpl_diag_forcas(Ptot, Fhoriz, Mvento, Mtrac, titulo):
    fig,ax=plt.subplots(figsize=(5,3.5))
    cats=["P_total\n(kgf)","F_horiz\n(kgf)","M_vento\n(kgf·m)","M_tração\n(kgf·m)"]
    vals=[Ptot,abs(Fhoriz),abs(Mvento),abs(Mtrac)]
    bars=ax.bar(cats,vals,color=["#1565C0","#FB8C00","#00897B","#7B1FA2"],
                edgecolor="white",linewidth=1.5)
    for bar,v in zip(bars,vals):
        ax.text(bar.get_x()+bar.get_width()/2,v+max(vals)*0.02,f"{v:.0f}",ha="center",va="bottom",fontsize=8)
    ax.set_title(titulo,fontsize=10,fontweight="bold",color="#0D1B2A")
    ax.set_ylabel("Valor",fontsize=9); ax.grid(axis="y",alpha=0.3); fig.tight_layout(); return fig

def _mpl_lm_pizza(lm, titulo):
    """Gráfico de pizza da lista de materiais."""
    labels=[]; vals=[]
    mapping={"concreto_m3":"Concreto (m³)","brita_m3":"Brita (m³)","aco_total_kg":"Aço total (kg)","forma_m2":"Forma (m²)"}
    for k,l in mapping.items():
        if k in lm and float(lm[k])>0: labels.append(l); vals.append(float(lm[k]))
    if not vals: return None
    fig,ax=plt.subplots(figsize=(4.5,3.2))
    wedge_colors=["#1565C0","#00897B","#FB8C00","#7B1FA2"][:len(vals)]
    ax.pie(vals,labels=labels,colors=wedge_colors,autopct="%1.0f%%",
           textprops={"fontsize":8},startangle=90)
    ax.set_title(titulo,fontsize=9,fontweight="bold",color="#0D1B2A")
    fig.tight_layout(); return fig


# ── Relatório Word — Tubulão Curto ────────────────────────────────────────────
def generate_word_tubulao(meta, params, res):
    doc=Document(); doc.styles["Normal"].font.name="Arial"
    _bk_header_doc(doc,"Tubulão Curto — Subestação Elétrica",meta)

    _bk_secao(doc,"1","Objetivo")
    p=doc.add_paragraph()
    p.add_run(f"Este documento apresenta a memória de cálculo para fundação em tubulão curto a céu aberto "
              f"(sem alargamento de base) referente ao projeto «{meta.get('projeto','—')}», "
              f"de propriedade de «{meta.get('cliente','—')}». "
              f"O dimensionamento verifica a capacidade de suporte do solo, "
              f"estabilidade ao tombamento e arrancamento, cisalhamento do fuste e armaduras, "
              f"em conformidade com NBR 6122:2022 e NBR 6118:2023.")
    p.runs[0].font.size=Pt(10)

    _bk_secao(doc,"2","Metodologia")
    _bk_subsecao(doc,"2.1  Tensão admissível do solo")
    _bk_formula(doc,"σ_adm = NSPT / 5  [kgf/cm²]   (Terzaghi & Peck — correlação empírica)")
    _bk_nota(doc,"Válida para solos coesivos a arenosos (NSPT 5-40). Validar com relatório geotécnico específico.")
    _bk_subsecao(doc,"2.2  Método de Grenoble (resistência lateral)")
    _bk_formula(doc,"Psu = (fa/10000)·π·r²·c + k·H·π·r²     [kgf]")
    _bk_formula(doc,"k = (Kp·γs + 2·c·√Kp) / D;    Kp = tan²(45°+φ/2)")
    _bk_subsecao(doc,"2.3  Método de Sulzberger (tombamento)")
    _bk_formula(doc,"FS = Rd_vertical / (Tcabos + F_vento)  ≥ 1,5   (NBR 6122:2022)")
    _bk_subsecao(doc,"2.4  Cone de arrancamento")
    _bk_formula(doc,"Ra = γs·V_solo + c·Ac  ≥  Tcabos + Fhoriz")
    _bk_subsecao(doc,"2.5  Cisalhamento no fuste — NBR 6118:2023 §17.4")
    _bk_formula(doc,"τwd = Vsd / (π·D·H)   ≤   τRd2 = 0,27·αv·fcd;    αv = 1 − fck/250")

    _bk_secao(doc,"3","Dados de Entrada")
    headers=["Parâmetro","Valor","Unidade"]
    rows=[
        ("NSPT",f"{params['NSPT']:.1f}","—"),
        ("H1 / H2 / H3",f"{params['H1']:.2f} / {params['H2']:.2f} / {params['H3']:.2f}","m"),
        ("H total fuste",f"{res['H']:.2f}","m"),
        ("Diâmetro D",f"{params['D']:.2f}","m"),
        ("fck concreto",f"{params['fck']:.0f}","MPa"),
        ("fcd (γc=1,4)",f"{res['fcd']:.1f}","kgf/cm²"),
        ("fyd (γs=1,15)",f"{res['fyd']:.0f}","kgf/cm²"),
        ("Cobrimento",f"{params['cobrimento_arm_cm']:.0f}","cm"),
        ("Peso total estrutura+equip",f"{params['Peso_Total']:.1f}","kgf"),
        ("Velocidade vento V₀",f"{params['V_kmh']:.0f}","km/h"),
        ("S1 / S2 / S3",f"{params['S1']:.2f} / {params['S2']:.2f} / {params['S3']:.2f}","—"),
        ("Vk calculado",f"{res['vk']:.2f}","m/s"),
        ("Pressão din. vento q",f"{res['q']:.1f}","N/m²"),
        ("Tração por cabo",f"{params['Tcabo']:.1f}","kgf"),
        ("Nº de cabos",f"{params['Ncabos']}","—"),
        ("Ângulo de tração",f"{params['Angulo_tracao_graus']:.1f}","°"),
        ("Altura de tracionamento",f"{params['H_tracionamento']:.2f}","m"),
        ("Coesão c_solo",f"{params['c_solo']:.0f}","kgf/m²"),
        ("Ângulo atrito φ",f"{params['ang_atrito']:.1f}","°"),
        ("γ_nat solo",f"{params['Solo']:.0f}","kgf/m³"),
    ]
    _bk_tabela(doc,headers,rows,[5,5,3])

    _bk_secao(doc,"4","Resultados")
    _bk_subsecao(doc,"4.1  Geometria e Pesos")
    rows4=[
        ("Área da base (Sfund)",f"{res['Sfund']:.4f} m²"),
        ("Perímetro do fuste",f"{res['Pfund']:.3f} m"),
        ("Volume de concreto",f"{res['Vconc']:.3f} m³"),
        ("Peso do concreto",f"{res['Pconc']:.1f} kgf"),
        ("Rz_vertical total",f"{res['Rz']:.1f} kgf"),
        ("Área proj. vento",f"{res['A_proj']:.3f} m²"),
    ]
    _bk_tabela(doc,["Parâmetro","Resultado"],[list(r) for r in rows4],[8,6])

    _bk_subsecao(doc,"4.2  Esforços atuantes")
    rows5=[
        ("F_vento",f"{res['F_xv']:.1f} kgf"),
        ("M_vento",f"{res['Mvento']:.1f} kgf·m"),
        ("Tc_total (cabos)",f"{res['Tc_tot']:.1f} kgf"),
        ("McY (momento tração Y)",f"{res['McY']:.1f} kgf·m"),
        ("McX (momento tração X)",f"{res['McX']:.1f} kgf·m"),
        ("Mtotal_Y",f"{res['Mtot_y']:.1f} kgf·m"),
        ("Mz (fletor no fuste)",f"{res['M_z']:.1f} kgf·m"),
    ]
    _bk_tabela(doc,["Esforço","Valor"],[list(r) for r in rows5],[8,6])

    # Gráfico de forças
    fig_f=_mpl_diag_forcas(res["Rz"],res["F_xv"],res["Mvento"],res["McY"],"Diagrama de Forças — Tubulão")
    _bk_fig_mpl(fig_f,doc,"Figura 1 — Diagrama de forças atuantes no tubulão")

    _bk_secao(doc,"5","Verificações de Segurança")
    v_ok="✅ ATENDE"; v_nok="❌ NÃO ATENDE"
    rows_v=[
        ("Capacidade vertical",f"FS = {res['FS_v']:.2f}",f"σ_adm={res['oadm']:.2f} kgf/cm²", v_ok if res['FS_v']>=1.0 else v_nok),
        ("Grenoble",f"Psu = {res['Psu']:.1f} kgf",f"Fext = {res['Tc_tot']+res['Fx']:.1f} kgf", v_ok if res['cond_g'] else v_nok),
        ("Sulzberger",f"FS = {res['FS_s']:.2f}","FS ≥ 1,5", v_ok if res['cond_s'] else v_nok),
        ("Cone arrancamento",f"Ra = {res['Ra']:.1f} kgf",f"Fext = {res['Tc_tot']+res['Fx']:.1f} kgf", v_ok if res['cond_c'] else v_nok),
        ("Cisalhamento fuste",f"τwd={res['twd']:.4f} kgf/cm²",f"τRd={res['tc']:.4f} kgf/cm²", v_ok if res['cis_ok'] else v_nok),
    ]
    _bk_tabela(doc,["Verificação","Resultado","Critério","Status"],[list(r) for r in rows_v],[5,4,4,3])

    _bk_secao(doc,"6","Armaduras (Pré-dimensionamento)")
    rows_a=[
        ("N1 — Longitudinais",f"{res['n1']} barras Ø{res['b1']:.1f}mm",f"As = {res['As_tot1']:.2f} cm²","NBR 6118"),
        ("N2 — Estribos",f"{res['n2']} estribos Ø{res['b2']:.1f}mm",f"As = {res['As_N2']:.2f} cm²/m","NBR 6118"),
    ]
    _bk_tabela(doc,["Armadura","Descrição","Área","Norma"],[list(r) for r in rows_a],[4,5,4,3])
    _bk_nota(doc,"Armaduras são pré-dimensionamento. Detalhamento executivo requer verificação por Engenheiro Civil (CREA).")

    _bk_secao(doc,"7","Lista de Materiais")
    lm=res["lista_materiais"]
    rows_lm=[
        (f"Concreto fck={params['fck']:.0f} MPa","Fuste tubulão",f"{lm['concreto_m3']:.3f} m³"),
        ("Brita — lastro 5 cm","Base da fundação",f"{lm['brita_m3']:.3f} m³"),
        ("Escavação","Mecânica/manual",f"{lm['escavacao_m3']:.3f} m³"),
        (f"Aço CA-50 (N1)",lm["aco_N1_descricao"],f"{lm['aco_N1_kg']:.2f} kg"),
        (f"Aço CA-60 (N2)",lm["aco_N2_descricao"],f"{lm['aco_N2_kg']:.2f} kg"),
        ("TOTAL AÇO","—",f"{lm['aco_total_kg']:.2f} kg"),
        ("Forma","Fuste + base",f"{lm['forma_m2']:.2f} m²"),
    ]
    _bk_tabela(doc,["Item","Descrição","Quantidade"],[list(r) for r in rows_lm],[5,5,4])
    fig_lm=_mpl_lm_pizza(lm,"Distribuição — Materiais")
    if fig_lm: _bk_fig_mpl(fig_lm,doc,"Figura 2 — Distribuição de materiais",w_inches=4.0)

    _bk_secao(doc,"8","Conclusão")
    all_ok=all([res["FS_v"]>=1.0,res["cond_g"],res["cond_s"],res["cond_c"],res["cis_ok"]])
    status="APROVADA" if all_ok else "REPROVADA — revisar dimensionamento"
    p=doc.add_paragraph()
    r=p.add_run(f"A fundação em tubulão curto dimensionada ESTÁ {'✅ APROVADA' if all_ok else '❌ REPROVADA'}.")
    r.bold=True; r.font.size=Pt(11); r.font.color.rgb=_rgb(BK_GREEN if all_ok else BK_RED)
    doc.add_paragraph(
        f"Diâmetro adotado: D = {params['D']:.2f} m | Profundidade total: H = {res['H']:.2f} m | "
        f"σ_adm = {res['oadm']:.2f} kgf/cm² | FS_vertical = {res['FS_v']:.2f} | FS_Sulzberger = {res['FS_s']:.2f}."
    ).runs[0].font.size=Pt(10)

    _bk_secao(doc,"9","Referências Bibliográficas")
    refs=["[1] ABNT NBR 6122:2022. Projeto e execução de fundações. ABNT.",
          "[2] ABNT NBR 6118:2023. Projeto de estruturas de concreto. ABNT.",
          "[3] ABNT NBR 6123:1988. Forças devidas ao vento em edificações. ABNT.",
          "[4] CINTRA, J.C.A.; AOKI, N. Fundações por estacas. Oficina de Textos, 2010.",
          "[5] VELLOSO, D.A.; LOPES, F.R. Fundações. COPPE/UFRJ, 2010."]
    for r in refs: doc.add_paragraph(r).runs[0].font.size=Pt(9)
    _bk_rodape(doc)
    buf=io.BytesIO(); doc.save(buf); buf.seek(0); return buf.getvalue()


# ── Relatório Word — Sapata Isolada ───────────────────────────────────────────
def generate_word_sapata(meta, params, res):
    doc=Document(); doc.styles["Normal"].font.name="Arial"
    _bk_header_doc(doc,"Sapata Isolada — Subestação Elétrica",meta)

    _bk_secao(doc,"1","Objetivo")
    p=doc.add_paragraph(
        f"Memória de cálculo de sapata isolada retangular com pedestal centralizado "
        f"para o projeto «{meta.get('projeto','—')}» — «{meta.get('cliente','—')}». "
        f"Verificações: tensão no solo, excentricidade, punção (NBR 6118 §19.5), "
        f"altura geométrica mínima e armadura de flexão.")
    p.runs[0].font.size=Pt(10)

    _bk_secao(doc,"2","Metodologia")
    _bk_subsecao(doc,"2.1  Tensão no solo — excentricidade")
    _bk_formula(doc,"σ = (P/A) ± (M·6)/(B·L²)   [kgf/m²]")
    _bk_formula(doc,"e = Mtotal / P  ≤  B/6   (núcleo central da fundação)")
    _bk_subsecao(doc,"2.2  Punção — NBR 6118:2023 §19.5")
    _bk_formula(doc,"u = 2(Px+Py) + 2π·d   (perímetro crítico a d/2 da face)")
    _bk_formula(doc,"v = P / (u·d·10000)  ≤  τRd2 = 0,27·αv·fcd   [kgf/cm²]")
    _bk_subsecao(doc,"2.3  Armadura de flexão")
    _bk_formula(doc,"As = M / (0,85·d·fcd)  ≥  As_min = 0,15%·bw·d   [cm²/m]")
    _bk_nota(doc,"Método simplificado de diagrama retangular — pré-dimensionamento.")

    _bk_secao(doc,"3","Dados de Entrada")
    rows=[
        ("NSPT",f"{params['NSPT']:.1f}","—"),
        ("Sapata Sx × Sy × Sz",f"{params['Sx']:.2f} × {params['Sy']:.2f} × {params['Sz']:.2f}","m"),
        ("Pedestal Px × Py × Pz",f"{params['Px']:.2f} × {params['Py']:.2f} × {params['Pz']:.2f}","m"),
        ("σ_adm (NSPT/5)",f"{res['oadm']:.2f}","kgf/cm²"),
        ("Área da base",f"{res['Abase']:.3f}","m²"),
        ("fck",f"{params['fck']:.0f}","MPa"),
        ("Peso estrutura+equip",f"{res['Peq']:.1f}","kgf"),
        ("Velocidade vento V₀",f"{params['V_kmh']:.0f}","km/h"),
        ("Vk calculado",f"{res['vk']:.2f}","m/s"),
        ("Tração por cabo",f"{params.get('Tcabo',0):.1f}","kgf"),
        ("Nº de cabos",f"{params.get('Ncabos',0)}","—"),
        ("Altura de tracionamento",f"{params.get('H_tracionamento',0):.2f}","m"),
    ]
    _bk_tabela(doc,["Parâmetro","Valor","Unidade"],[list(r) for r in rows],[5,5,3])

    _bk_secao(doc,"4","Resultados")
    _bk_subsecao(doc,"4.1  Pesos e Esforços")
    rows4=[
        ("Peso concreto fundação",f"{res['Pconc']:.1f} kgf"),
        ("Peso total (P)",f"{res['Ptot']:.1f} kgf"),
        ("F_vento",f"{res['F_yv']:.1f} kgf"),
        ("M_vento",f"{res['Mvento']:.1f} kgf·m"),
        ("M_tracionamento Y",f"{res['McY']:.1f} kgf·m"),
        ("Mtotal Y (dimensionante)",f"{res['Mtot_y']:.1f} kgf·m"),
        ("Excentricidade e",f"{res['e']:.4f} m"),
        ("Limite e_lim (B/6)",f"{res['e_lim']:.4f} m"),
    ]
    _bk_tabela(doc,["Parâmetro","Resultado"],[list(r) for r in rows4],[8,6])

    _bk_subsecao(doc,"4.2  Tensões no solo")
    rows_t=[
        ("σ_superior (kgf/cm²)",f"{res['s_sup_k']:.4f}",f"≤ {res['oadm']:.2f}","✅ ATENDE" if res['t_sup_ok'] else "❌ NÃO ATENDE"),
        ("σ_inferior (kgf/cm²)",f"{res['s_inf_k']:.4f}","≥ 0","✅ ATENDE" if res['t_inf_ok'] else "❌ NÃO ATENDE"),
        ("Excentricidade e",f"{res['e']:.4f} m",f"≤ {res['e_lim']:.4f} m","✅ ATENDE" if res['exc_ok'] else "❌ NÃO ATENDE"),
    ]
    _bk_tabela(doc,["Tensão","Calculado","Limite","Status"],[list(r) for r in rows_t],[5,4,4,3])

    fig_t=_mpl_tensoes_solo(["σ_sup","σ_inf","σ_adm"],[res['s_sup_k'],max(res['s_inf_k'],0),res['oadm']],
                             res['oadm'],"Tensões no Solo — Sapata Isolada")
    _bk_fig_mpl(fig_t,doc,"Figura 1 — Distribuição de tensões no solo")

    _bk_secao(doc,"5","Verificações de Segurança")
    v_ok="✅ ATENDE"; v_nok="❌ NÃO ATENDE"
    rows_v=[
        ("Excentricidade (e ≤ B/6)",f"e={res['e']:.4f} ≤ {res['e_lim']:.4f} m","✅ ATENDE" if res['exc_ok'] else v_nok),
        ("σ_sup ≤ σ_adm",f"{res['s_sup_k']:.4f} ≤ {res['oadm']:.2f} kgf/cm²","✅ ATENDE" if res['t_sup_ok'] else v_nok),
        ("σ_inf ≥ 0",f"{res['s_inf_k']:.4f} kgf/cm²","✅ ATENDE" if res['t_inf_ok'] else v_nok),
        ("Punção v ≤ τRd",f"v={res['v']:.4f} ≤ τRd={res['trd']:.4f} kgf/cm²","✅ ATENDE" if res['cis_ok'] else v_nok),
        ("Altura geom. Sz ≥ Hmin",f"Sz={res['Sz']:.3f} ≥ Hmin={res['Hmin']:.3f} m","✅ ATENDE" if res['alt_ok'] else v_nok),
        ("FS vertical ≥ 1,0",f"FS={res['FS_v']:.2f}","✅ ATENDE" if res['FS_v']>=1.0 else v_nok),
    ]
    _bk_tabela(doc,["Verificação","Resultado","Status"],[list(r) for r in rows_v],[7,5,4])

    _bk_secao(doc,"6","Armaduras")
    rows_a=[
        ("As_x calculada",f"{res['As_x']:.3f} cm²/m"),
        ("As_x mínima (0,15%)",f"{res['Asm_x']:.3f} cm²/m"),
        ("As_x ADOTADA",f"{res['Asad_x']:.3f} cm²/m"),
        ("As_y calculada",f"{res['As_y']:.3f} cm²/m"),
        ("As_y mínima (0,15%)",f"{res['Asm_y']:.3f} cm²/m"),
        ("As_y ADOTADA",f"{res['Asad_y']:.3f} cm²/m"),
    ]
    _bk_tabela(doc,["Armadura","Valor"],[list(r) for r in rows_a],[8,6])

    _bk_secao(doc,"7","Lista de Materiais")
    lm=res["lista_materiais"]
    rows_lm=[
        (f"Concreto fck={params['fck']:.0f} MPa","Sapata + pedestal",f"{lm['concreto_m3']:.3f} m³"),
        ("Brita — lastro 5 cm","Base",f"{lm['brita_m3']:.3f} m³"),
        ("Escavação","—",f"{lm['escavacao_m3']:.3f} m³"),
        ("Aço dir. X",f"{lm['aco_dir_x_cm2m']:.2f} cm²/m","—"),
        ("Aço dir. Y",f"{lm['aco_dir_y_cm2m']:.2f} cm²/m","—"),
        ("TOTAL AÇO","—",f"{lm['aco_total_kg']:.2f} kg"),
        ("Forma","—",f"{lm['forma_m2']:.2f} m²"),
    ]
    _bk_tabela(doc,["Item","Detalhe","Quantidade"],[list(r) for r in rows_lm],[5,5,4])

    _bk_secao(doc,"8","Conclusão")
    all_ok=all([res['exc_ok'],res['t_sup_ok'],res['t_inf_ok'],res['cis_ok'],res['alt_ok'],res['FS_v']>=1.0])
    p=doc.add_paragraph()
    r=p.add_run(f"Sapata isolada: {'✅ APROVADA' if all_ok else '❌ REPROVADA'}")
    r.bold=True; r.font.size=Pt(11); r.font.color.rgb=_rgb(BK_GREEN if all_ok else BK_RED)
    doc.add_paragraph(f"Sapata {res['Sx']:.2f}×{res['Sy']:.2f}×{res['Sz']:.2f}m | Pedestal {res['Px']:.2f}×{res['Py']:.2f}×{res['Pz']:.2f}m | σ_adm={res['oadm']:.2f} kgf/cm²").runs[0].font.size=Pt(10)

    _bk_secao(doc,"9","Referências"); refs=["[1] ABNT NBR 6122:2022.","[2] ABNT NBR 6118:2023.","[3] ABNT NBR 6123:1988."]
    for rf in refs: doc.add_paragraph(rf).runs[0].font.size=Pt(9)
    _bk_rodape(doc)
    buf=io.BytesIO(); doc.save(buf); buf.seek(0); return buf.getvalue()


# ── Relatório Word — Sapata Corrida 2 Pedestais ───────────────────────────────
def generate_word_sapata_corrida(meta, params, res):
    doc=Document(); doc.styles["Normal"].font.name="Arial"
    _bk_header_doc(doc,"Sapata Corrida com 2 Pedestais — Subestação Elétrica",meta)

    _bk_secao(doc,"1","Objetivo")
    p=doc.add_paragraph(
        f"Memória de cálculo de sapata corrida com dois pedestais para o projeto "
        f"«{meta.get('projeto','—')}» — «{meta.get('cliente','—')}». "
        f"Considera esforços de vento (NBR 6123:1988) e tracionamento de cabos. "
        f"Verificações: excentricidade, tensões no solo, cisalhamento e altura mínima.")
    p.runs[0].font.size=Pt(10)

    _bk_secao(doc,"2","Metodologia")
    _bk_subsecao(doc,"2.1  Carregamentos combinados (vento + tracionamento)")
    _bk_formula(doc,"Mtotal = Mvento + McY = (F_vento·H/2) + (Tcabo·sin(α)·H_t)")
    _bk_formula(doc,"F_horiz = F_vento + Tcabo·cos(α)   [kgf]")
    _bk_subsecao(doc,"2.2  Tensões no solo")
    _bk_formula(doc,"σ = P/A ± M/Wy;   Wy = Sy·Sx²/6   [kgf/m²]")
    _bk_formula(doc,"e = Mtotal/P  ≤  Sx/6  (núcleo central — NBR 6122)")
    _bk_subsecao(doc,"2.3  Cisalhamento — NBR 6118:2023 §17.4")
    _bk_formula(doc,"u_total = 2×[2(Px+Py)+2π·d];  v = P/(u_total·d)  ≤  τRd2 = 0,27·αv·fcd")

    _bk_secao(doc,"3","Dados de Entrada")
    Tc=res.get("Tcabo",0); Nc=res.get("Nc",0); ang=res.get("ang_t",0); Ht=res.get("H_t",0)
    rows=[
        ("NSPT",f"{res['NSPT']:.1f}","—"),
        ("Sapata Sx × Sy × Sz",f"{res['Sx']:.2f} × {res['Sy']:.2f} × {res['Sz']:.2f}","m"),
        ("Pedestal Px × Py × Pz",f"{res['Px']:.2f} × {res['Py']:.2f} × {res['Pz']:.2f}","m"),
        ("Dist. eixo-eixo",f"{res['d_ee']:.2f}","m"),
        ("σ_adm (NSPT/5)",f"{res['oadm']:.2f}","kgf/cm²"),
        ("fck",f"{res['fck']:.0f}","MPa"),
        ("Peso estrutura+equip",f"{res['Peq']:.1f}","kgf"),
        ("Vel. vento V₀",f"{res['V_kmh']:.0f}","km/h"),
        ("Área proj. vento",f"{res['A_vento']:.3f}","m²"),
        ("Tração por cabo",f"{Tc:.1f}","kgf"),
        ("Nº de cabos",f"{Nc}","—"),
        ("Ângulo de tração α",f"{ang:.1f}","°"),
        ("Altura de tracionamento",f"{Ht:.2f}","m"),
    ]
    _bk_tabela(doc,["Parâmetro","Valor","Unidade"],[list(r) for r in rows],[5,5,3])

    _bk_secao(doc,"4","Resultados")
    _bk_subsecao(doc,"4.1  Volumes e Pesos")
    rows4=[
        ("V_sapata",f"{res['Vs']:.3f} m³"),("V_pedestais (2×)",f"{res['Vp']:.3f} m³"),
        ("V_total concreto",f"{res['Vtot']:.3f} m³"),("Peso concreto",f"{res['pconc']:.1f} kgf"),
        ("Peso total aplicado",f"{res['Ptot']:.1f} kgf"),
    ]
    _bk_tabela(doc,["Grandeza","Valor"],[list(r) for r in rows4],[8,6])

    _bk_subsecao(doc,"4.2  Esforços atuantes")
    rows5=[
        ("F_vento",f"{res['F_xv']:.1f} kgf"),("M_vento",f"{res['Mvento']:.1f} kgf·m"),
        ("Tc_total cabos",f"{res['Tc_tot']:.1f} kgf"),
        ("Mc_Y (tracionamento)",f"{res['McY']:.1f} kgf·m"),
        ("Mc_X (tracionamento)",f"{res['McX']:.1f} kgf·m"),
        ("Mtotal (dimensionante)",f"{res['Mtot']:.1f} kgf·m"),
        ("F_horiz total",f"{res['Fhoriz']:.1f} kgf"),
    ]
    _bk_tabela(doc,["Esforço","Valor"],[list(r) for r in rows5],[8,6])

    _bk_subsecao(doc,"4.3  Tensões no solo")
    rows_t=[
        ("σ_med",f"{res['o_med']/10000:.4f} kgf/cm²",f"≤ {res['oadm']:.2f}","✅ ATENDE" if res['tmax_ok'] else "❌ NÃO ATENDE"),
        ("σ_max",f"{res['smax']/10000:.4f} kgf/cm²",f"≤ {res['oadm']:.2f}","✅ ATENDE" if res['tmax_ok'] else "❌ NÃO ATENDE"),
        ("σ_min",f"{res['smin']/10000:.4f} kgf/cm²","≥ 0","✅ ATENDE" if res['tmin_ok'] else "❌ NÃO ATENDE"),
    ]
    _bk_tabela(doc,["Tensão","Calculado","Limite","Status"],[list(r) for r in rows_t],[5,4,4,3])

    # Gráfico de forças
    fig_f=_mpl_diag_forcas(res["Ptot"],res["Fhoriz"],res["Mvento"],res["McY"],"Forças — Sapata Corrida")
    _bk_fig_mpl(fig_f,doc,"Figura 1 — Diagrama de forças atuantes na sapata corrida")

    smax_kgf=res["smax"]/10000.0; smin_kgf=max(res["smin"]/10000.0,0)
    fig_t=_mpl_tensoes_solo(["σ_max","σ_min","σ_adm"],[smax_kgf,smin_kgf,res["oadm"]],
                             res["oadm"],"Tensões no Solo — Sapata Corrida")
    _bk_fig_mpl(fig_t,doc,"Figura 2 — Distribuição de tensões no solo")

    _bk_secao(doc,"5","Verificações de Segurança")
    v_ok="✅ ATENDE"; v_nok="❌ NÃO ATENDE"
    rows_v=[
        ("Excentricidade (e ≤ Sx/6)",f"e={res['e']:.4f} ≤ {res['e_lim']:.4f} m",v_ok if res['exc_ok'] else v_nok),
        ("σ_max ≤ σ_adm",f"{smax_kgf:.4f} ≤ {res['oadm']:.2f} kgf/cm²",v_ok if res['tmax_ok'] else v_nok),
        ("σ_min ≥ 0",f"{smin_kgf:.4f} kgf/cm²",v_ok if res['tmin_ok'] else v_nok),
        ("Cisalhamento v ≤ τRd",f"v={res['v']:.4f} ≤ τRd={res['trd']:.4f} kgf/cm²",v_ok if res['cis_ok'] else v_nok),
        ("Altura Sz ≥ Hmin",f"Sz={res['Sz']:.3f} ≥ Hmin={res['Hmin']:.3f} m",v_ok if res['alt_ok'] else v_nok),
    ]
    _bk_tabela(doc,["Verificação","Resultado","Status"],[list(r) for r in rows_v],[7,5,4])

    _bk_secao(doc,"6","Armaduras")
    rows_a=[
        ("As_x calc / min / adotada",f"{res['Asx']:.3f} / {res['Asm']:.3f} / {res['Asad_x']:.3f} cm²/m"),
        ("As_y calc / min / adotada",f"{res['Asy']:.3f} / {res['Asm']:.3f} / {res['Asad_y']:.3f} cm²/m"),
    ]
    _bk_tabela(doc,["Armadura","Valor"],[list(r) for r in rows_a],[8,6])

    _bk_secao(doc,"7","Lista de Materiais")
    lm=res["lista_materiais"]
    rows_lm=[
        (f"Concreto fck={res['fck']:.0f} MPa","Sapata+pedestais",f"{lm['concreto_m3']:.3f} m³"),
        ("Brita — lastro 5 cm","Base",f"{lm['brita_m3']:.3f} m³"),
        ("Escavação","—",f"{lm['escavacao_m3']:.3f} m³"),
        ("Aço dir. X",f"{lm['aco_dir_x_cm2m']:.2f} cm²/m","—"),
        ("Aço dir. Y",f"{lm['aco_dir_y_cm2m']:.2f} cm²/m","—"),
        ("TOTAL AÇO","—",f"{lm['aco_total_kg']:.2f} kg"),
        ("Forma","—",f"{lm['forma_m2']:.2f} m²"),
    ]
    _bk_tabela(doc,["Item","Detalhe","Quantidade"],[list(r) for r in rows_lm],[5,5,4])

    _bk_secao(doc,"8","Conclusão")
    all_ok=all([res['exc_ok'],res['tmax_ok'],res['tmin_ok'],res['cis_ok'],res['alt_ok']])
    p=doc.add_paragraph()
    r=p.add_run(f"Sapata corrida: {'✅ APROVADA' if all_ok else '❌ REPROVADA'}")
    r.bold=True; r.font.size=Pt(11); r.font.color.rgb=_rgb(BK_GREEN if all_ok else BK_RED)
    doc.add_paragraph(f"Dims: {res['Sx']:.2f}×{res['Sy']:.2f}×{res['Sz']:.2f}m | Ped:{res['Px']:.2f}×{res['Py']:.2f}×{res['Pz']:.2f}m | "
                      f"σ_adm={res['oadm']:.2f} kgf/cm² | e={res['e']:.4f} m").runs[0].font.size=Pt(10)
    _bk_nota(doc,"Tracionamento de cabos considerado: Tc="+f"{res['Tc_tot']:.1f} kgf, McY={res['McY']:.1f} kgf·m.")

    _bk_secao(doc,"9","Referências")
    for rf in ["[1] ABNT NBR 6122:2022.","[2] ABNT NBR 6118:2023.","[3] ABNT NBR 6123:1988."]:
        doc.add_paragraph(rf).runs[0].font.size=Pt(9)
    _bk_rodape(doc)
    buf=io.BytesIO(); doc.save(buf); buf.seek(0); return buf.getvalue()


# ── Relatório Word — Base/Bacia Transformador ─────────────────────────────────
def generate_word_trafo(meta, params, res):
    doc=Document(); doc.styles["Normal"].font.name="Arial"
    _bk_header_doc(doc,"Base e Bacia de Contenção — Transformador de Potência",meta)

    _bk_secao(doc,"1","Objetivo")
    p=doc.add_paragraph(
        f"Memória de cálculo de base (radier + pedestais) e bacia de contenção de óleo "
        f"para transformador de potência no projeto «{meta.get('projeto','—')}». "
        f"Verificações: tensão no solo em 3 casos de carregamento, necessidade de estacas "
        f"e capacidade da bacia (NBR 13231:2015).")
    p.runs[0].font.size=Pt(10)

    _bk_secao(doc,"2","Metodologia")
    _bk_subsecao(doc,"2.1  Tensão no solo — casos de carregamento")
    _bk_formula(doc,"σ_max = (P_total/A_radier) + (M/W_res)   [kgf/cm²]")
    _bk_formula(doc,"W_res = Wr·Lr²/6   (módulo resistente do radier)")
    _bk_subsecao(doc,"2.2  Bacia de contenção — NBR 13231:2015 §6.4.2")
    _bk_formula(doc,"V_bacia_útil ≥ 110% × V_óleo  (volume em m³)")
    _bk_nota(doc,"NBR 13231:2015 exige V_bacia ≥ 110% V_óleo. Verificação simplificada (20%) disponível para referência.")
    _bk_subsecao(doc,"2.3  Capacidade de estacas — Decourt-Quaresma simplificado")
    _bk_formula(doc,"Cap_estaca = σ_adm_prof × A_estaca × 16,5")

    _bk_secao(doc,"3","Dados de Entrada")
    rows=[
        ("Peso transformador",f"{res['Ptr']:.2f}","tf"),
        ("Volume de óleo",f"{res['Voleo']:.0f}","litros"),
        ("σ_adm superfície",f"{res['sadm_s']:.3f}","kgf/cm²"),
        ("σ_adm profundidade",f"{res['sadm_p']:.3f}","kgf/cm²"),
        ("Profundidade escavação",f"{params['profundidade_escavacao']:.2f}","m"),
        ("Radier L × W × H",f"{res['Lr']:.2f} × {res['Wr']:.2f} × {res['Hr']:.2f}","m"),
        ("Pedestal L × W × H (2×)",f"{res['Lp']:.2f} × {res['Wp']:.2f} × {res['Hp']:.2f}","m"),
        ("Bacia C × L × H",f"{res['Cb']:.2f} × {res['Lb']:.2f} × {res['Ab']:.2f}","m"),
        ("Ø estaca / Prof.",f"{res['de']:.2f} m / {res['pe']:.2f} m","—"),
    ]
    _bk_tabela(doc,["Parâmetro","Valor","Unidade"],[list(r) for r in rows],[5,5,3])

    _bk_secao(doc,"4","Resultados")
    _bk_subsecao(doc,"4.1  Pesos e Geometria")
    rows4=[
        ("Área radier",f"{res['Ar']:.2f} m²"),("Volume radier",f"{res['Vr']:.3f} m³"),
        ("Volume pedestais",f"{res['Vpd']:.3f} m³"),("Volume total concreto",f"{res['Vc']:.3f} m³"),
        ("Peso radier",f"{res['Pr']:.3f} tf"),("Peso pedestais",f"{res['Ppd']:.3f} tf"),
        ("Peso brita (5 cm)",f"{res['Pbrita']:.3f} tf"),("Peso TOTAL",f"{res['Ptot']:.3f} tf"),
        ("σ_médio",f"{res['sigma_medio']:.4f} kgf/cm²"),
    ]
    _bk_tabela(doc,["Grandeza","Valor"],[list(r) for r in rows4],[9,5])

    _bk_subsecao(doc,"4.2  Casos de carregamento")
    rows_c=[(c["descricao"],f"{c['M_tf_m']:.2f} tf·m",f"{c['sigma_max_kgfcm2']:.4f} kgf/cm²",
             "✅ ATENDE" if c["status"]=="ATENDIDO" else "❌ NÃO ATENDE") for c in res["casos"]]
    _bk_tabela(doc,["Caso","M (tf·m)","σ_max (kgf/cm²)","Status"],[list(r) for r in rows_c],[7,3,4,3])

    vals=[c["sigma_max_kgfcm2"] for c in res["casos"]]
    fig_c=_mpl_tensoes_solo([f"Caso {i+1}" for i in range(len(vals))],vals,res["sadm_s"],"Tensões por Caso — Base Trafo")
    _bk_fig_mpl(fig_c,doc,"Figura 1 — Tensão máxima por caso de carregamento")

    _bk_secao(doc,"5","Fundação")
    p_tipo=doc.add_paragraph(); r_t=p_tipo.add_run(f"Tipo adotado: {res['tipo']}  ")
    r_t.bold=True; r_t.font.size=Pt(11); r_t.font.color.rgb=_rgb(BK_BLUE)
    if res["usar_e"]:
        rows_e=[
            ("Número de estacas",f"{res['ne']}"),("Arranjo",f"{res['nl']} linhas × {res['nc']} colunas"),
            ("Ø estaca",f"{res['de']:.2f} m"),("Capacidade/estaca",f"{res['cap_e']:.0f} kgf"),
            ("Carga/estaca",f"{res['cp_e']:.0f} kgf"),("FS estacas",f"{res['FS_e']:.2f}"),
        ]
        _bk_tabela(doc,["Parâmetro","Valor"],[list(r) for r in rows_e],[8,6])
        fig_e=_mpl_diag_forcas(res["Ptot"]*1000,res["cp_e"],res["cap_e"],res["FS_e"]*1000,"Estacas — Comparativo")
        _bk_fig_mpl(fig_e,doc,"Figura 2 — Carregamento e capacidade das estacas")

    _bk_secao(doc,"6","Bacia de Contenção — NBR 13231:2015")
    rows_b=[
        ("Volume de óleo",f"{res['Voleo']:.0f} L","—"),
        ("Volume requerido (NBR 110%)",f"{res['target_nbr']:.3f} m³","≥ mandatório"),
        ("Volume ref. simplificado (20%)",f"{res['target_20']:.3f} m³","referência"),
        ("Área bacia",f"{res['Ab_area']:.2f} m²","—"),
        ("Volume útil (80% geométrico)",f"{res['Vu']:.3f} m³","—"),
        ("STATUS NBR 13231",
         "✅ ATENDE" if res['bacia_ok'] else "❌ NÃO ATENDE — ampliar bacia",
         f"≥ {res['target_nbr']:.3f} m³"),
    ]
    _bk_tabela(doc,["Parâmetro","Valor","Critério"],[list(r) for r in rows_b],[6,4,5])

    _bk_secao(doc,"7","Aço Total")
    rows_a=[
        ("Radier",f"{res['pa_rad']:.1f} kg"),("Pedestais",f"{res['pa_ped']:.1f} kg"),
        ("Estacas",f"{res['pa_e']:.1f} kg"),("Blocos de coroamento",f"{res['pabl']:.1f} kg"),
        ("TOTAL",f"{res['pa_tot']:.1f} kg"),
    ]
    _bk_tabela(doc,["Componente","Peso (kg)"],[list(r) for r in rows_a],[9,5])
    fig_lm_data={"concreto_m3":res['Vc'],"brita_m3":res['Ar']*0.05,"aco_total_kg":res['pa_tot']}
    fig_lm=_mpl_lm_pizza(fig_lm_data,"Materiais — Base Trafo")
    if fig_lm: _bk_fig_mpl(fig_lm,doc,"Figura 3 — Distribuição de materiais",w_inches=4.0)

    _bk_secao(doc,"8","Conclusão")
    all_ok=all(c["status"]=="ATENDIDO" for c in res["casos"]) and res["bacia_ok"]
    p=doc.add_paragraph()
    r=p.add_run(f"Base/Bacia: {'✅ APROVADA' if all_ok else '❌ REVISAR'}")
    r.bold=True; r.font.size=Pt(11); r.font.color.rgb=_rgb(BK_GREEN if all_ok else BK_RED)
    doc.add_paragraph(
        f"Radier {res['Lr']:.2f}×{res['Wr']:.2f}m | P_total={res['Ptot']:.2f} tf | "
        f"σ_max={res['smax_p']:.4f} kgf/cm² | Bacia V_útil={res['Vu']:.2f} m³ | Tipo: {res['tipo']}."
    ).runs[0].font.size=Pt(10)

    _bk_secao(doc,"9","Referências")
    for rf in ["[1] ABNT NBR 6122:2022.","[2] ABNT NBR 6118:2023.",
               "[3] ABNT NBR 13231:2015. Proteção contra incêndio em SE elétricas."]:
        doc.add_paragraph(rf).runs[0].font.size=Pt(9)
    _bk_rodape(doc)
    buf=io.BytesIO(); doc.save(buf); buf.seek(0); return buf.getvalue()


# ═══════════════════════════════════════════════════════════════════════════════
# UI STREAMLIT — COMPONENTES REUTILIZÁVEIS
# ═══════════════════════════════════════════════════════════════════════════════
def _badge(ok, txt_ok, txt_nok):
    if ok: st.success(f"✅ {txt_ok}")
    else:  st.error(f"❌ {txt_nok}")

def _metricas(cols_data):
    """cols_data = [(label, value, delta?), ...]"""
    cols = st.columns(len(cols_data))
    for col, (lbl, val, *rest) in zip(cols, cols_data):
        col.metric(lbl, val, delta=rest[0] if rest else None)

def _sidebar_projeto(prefix):
    st.sidebar.markdown('<div class="sidebar-header">📋 Identificação do Projeto</div>', unsafe_allow_html=True)
    cliente   = st.sidebar.text_input("Cliente",    value="ENERGISA - ES",          key=f"{prefix}_cli")
    projeto   = st.sidebar.text_input("Projeto",    value="Subestação LAGARTOS II",  key=f"{prefix}_prj")
    documento = st.sidebar.text_input("Documento",  value="MC-FUN-001",              key=f"{prefix}_doc")
    referencia= st.sidebar.text_input("Revisão/Ref",value="R00 — Emissão inicial",   key=f"{prefix}_ref")
    st.sidebar.markdown("---")
    st.sidebar.markdown("**BK Engenharia e Tecnologia**  \n*BK Fundações v3.0*")
    return dict(cliente=cliente, projeto=projeto, documento=documento, referencia=referencia)

def _grupo(titulo):
    st.markdown(f'<div class="form-group-title">{titulo}</div>', unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# ABA 1 — TUBULÃO CURTO
# ═══════════════════════════════════════════════════════════════════════════════
def aba_tubulao():
    st.markdown('<div class="section-title">🔩 Tubulão Curto a Céu Aberto</div>', unsafe_allow_html=True)
    meta = _sidebar_projeto("tub")

    with st.form("form_tubulao"):
        c1, c2, c3 = st.columns(3)

        with c1:
            _grupo("🌍 Solo e Geometria")
            NSPT  = st.number_input("SPT (NSPT)",          value=6.0,  min_value=1.0, step=1.0)
            H1    = st.number_input("H1 — camada 1 (m)",   value=1.0,  step=0.1)
            H2    = st.number_input("H2 — camada 2 (m)",   value=1.0,  step=0.1)
            H3    = st.number_input("H3 — camada 3 (m)",   value=0.0,  step=0.1)
            D     = st.number_input("Diâmetro D (m)",       value=0.80, min_value=0.2, step=0.05)
            N_bas = st.number_input("Nº de bases",          value=1,    min_value=1,   step=1)
            Solo  = st.number_input("γ_nat solo (kgf/m³)",  value=1850.0)
            y_ag  = st.number_input("γ_água (kgf/m³)",      value=800.0)
            c_sol = st.number_input("Coesão c (kgf/m²)",    value=5000.0)
            ang_a = st.number_input("Ângulo atrito φ (°)",  value=15.0)

        with c2:
            _grupo("🧱 Concreto e Estrutura")
            fck   = st.number_input("fck (MPa)",            value=25.0, step=5.0)
            cob   = st.number_input("Cobrimento (cm)",      value=4.0)
            Ptt   = st.number_input("Peso total (kgf)",     value=356.0)
            H_tot = st.number_input("H total estr+equip (m)",value=3.21)
            H_eq  = st.number_input("Altura equipamento (m)",value=0.0)
            L_est = st.number_input("Largura proj. vento (m)",value=0.2)
            gc    = st.number_input("γ_concreto (kgf/m³)",  value=2500.0)
            b1    = st.number_input("Bitola N1 (mm)",       value=12.5)
            b2    = st.number_input("Bitola N2 (mm)",       value=6.3)
            e1    = st.number_input("Espaç. N1 (m)",        value=0.20)
            e2    = st.number_input("Espaç. N2 (m)",        value=0.15)

        with c3:
            _grupo("💨 Vento — NBR 6123")
            V_kmh = st.number_input("V₀ (km/h)",     value=150.0)
            S1    = st.number_input("S1",             value=1.0)
            S2    = st.number_input("S2",             value=0.88)
            S3    = st.number_input("S3",             value=1.1)
            st.markdown("---")
            _grupo("⚡ Tracionamento de Cabos")
            Tcabo = st.number_input("Tração por cabo (kgf)",   value=0.0)
            Ncab  = st.number_input("Nº de cabos",             value=0, min_value=0, step=1)
            Ang_t = st.number_input("Ângulo de tração (°)",    value=0.0)
            H_t   = st.number_input("Altura do tracionamento (m)", value=0.0,
                                    help="Ponto de aplicação da força de tração medido da base do tubulão")
            F_ext = st.number_input("F_ext horizontal adicional (kgf)", value=0.0)
            fa    = st.selectbox("Fator fa (Grenoble)", [0.7, 0.9], index=1,
                                 help="0,7 areia / 0,9 argila")

        submitted = st.form_submit_button("⚡ Calcular Tubulão", type="primary", use_container_width=True)

    if not submitted:
        st.info("ℹ️ Preencha os dados no formulário acima e clique em **Calcular Tubulão**.")
        return

    params = dict(NSPT=NSPT,H1=H1,H2=H2,H3=H3,D=D,N_bases=int(N_bas),H_total=H_tot,
                  H_equip=H_eq,L_est_equip=L_est,fck=fck,cobrimento_arm_cm=cob,
                  Peso_Total=Ptt,V_kmh=V_kmh,S1=S1,S2=S2,S3=S3,
                  Tcabo=Tcabo,Ncabos=int(Ncab),Angulo_tracao_graus=Ang_t,
                  H_tracionamento=H_t,F_ext=F_ext,Solo=Solo,y_agua=y_ag,
                  c_solo=c_sol,ang_atrito=ang_a,bitola_N1_mm=b1,bitola_N2_mm=b2,
                  espac_N1_m=e1,espac_N2_m=e2,fa_grenoble=fa,gamma_conc=gc)
    res = calcula_tubulao_curto(params)

    st.markdown("### 📊 Resultados")
    _metricas([
        ("σ_adm solo", f"{res['oadm']:.2f} kgf/cm²"),
        ("H total fuste", f"{res['H']:.2f} m"),
        ("F_vento", f"{res['F_xv']:.1f} kgf"),
        ("M_z (fletor)", f"{res['M_z']:.1f} kgf·m"),
        ("FS Sulzberger", f"{res['FS_s']:.2f}"),
        ("FS Vertical", f"{res['FS_v']:.2f}"),
    ])

    st.markdown("#### ✅ Verificações")
    r1, r2 = st.columns(2)
    with r1:
        _badge(res["cis_ok"],  f"Cisalhamento τwd={res['twd']:.4f} ≤ τRd={res['tc']:.4f} kgf/cm²","Cisalhamento NÃO ATENDIDO")
        _badge(res["cond_g"],  f"Grenoble — Psu={res['Psu']:.1f} kgf","Grenoble NÃO ATENDIDO")
        _badge(res["FS_v"]>=1.0, f"FS vertical = {res['FS_v']:.2f}","FS vertical < 1,0")
    with r2:
        _badge(res["cond_s"],  f"Sulzberger — FS={res['FS_s']:.2f} ≥ 1,5","Sulzberger NÃO ATENDIDO (FS<1,5)")
        _badge(res["cond_c"],  f"Cone arrancamento — Ra={res['Ra']:.1f} kgf","Cone NÃO ATENDIDO")

    st.markdown("#### 📐 Armaduras")
    st.info(f"**N1:** {res['n1']} barras Ø{res['b1']:.1f}mm  |  "
            f"**N2:** {res['n2']} estribos Ø{res['b2']:.1f}mm  |  "
            f"**As_N1:** {res['As_tot1']:.2f} cm²")

    import pandas as pd
    st.markdown("#### 📦 Lista de Materiais")
    lm = res["lista_materiais"]
    df = pd.DataFrame([{"Item": k.replace("_"," "), "Valor": v} for k,v in lm.items()])
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.markdown("#### 📈 Visualizações")
    g1, g2 = st.columns(2)
    with g1: st.plotly_chart(plot_tubulao_3d(D, res["H"]), use_container_width=True)
    with g2: st.plotly_chart(plot_tensoes_tubulao(res["oadm"], D), use_container_width=True)

    st.markdown("---")
    docx_bytes = generate_word_tubulao(meta, params, res)
    nome = f"MC_Tubulao_{meta['projeto'].replace(' ','_')}_R00.docx"
    st.download_button("📥 Baixar Relatório Word (.docx)", data=docx_bytes,
                       file_name=nome, mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       use_container_width=True)
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} — BK Engenharia v3.0")


# ═══════════════════════════════════════════════════════════════════════════════
# ABA 2 — SAPATA ISOLADA
# ═══════════════════════════════════════════════════════════════════════════════
def aba_sapata():
    st.markdown('<div class="section-title">🧱 Sapata Isolada / Radier</div>', unsafe_allow_html=True)
    meta = _sidebar_projeto("sap")

    with st.form("form_sapata"):
        c1, c2, c3 = st.columns(3)

        with c1:
            _grupo("📐 Geometria")
            Px = st.number_input("Px pedestal (m)",  value=2.0, step=0.1)
            Py = st.number_input("Py pedestal (m)",  value=2.0, step=0.1)
            Pz = st.number_input("Pz pedestal (m)",  value=0.2, step=0.05)
            Sx = st.number_input("Sx sapata (m)",    value=2.0, step=0.1)
            Sy = st.number_input("Sy sapata (m)",    value=2.0, step=0.1)
            Sz = st.number_input("Sz sapata (m)",    value=0.2, step=0.05)
            NSPT = st.number_input("SPT (NSPT)",     value=6.0, min_value=1.0, step=1.0)
            fck  = st.number_input("fck (MPa)",      value=25.0, step=5.0)
            cob  = st.number_input("Cobrimento (cm)",value=4.0)

        with c2:
            _grupo("⚖️ Cargas e Materiais")
            Peq  = st.number_input("Peso estr+equip (kgf)", value=856.0)
            gc   = st.number_input("γ_concreto (kgf/m³)",   value=2500.0)
            Solo = st.number_input("γ_nat solo (kgf/m³)",   value=1850.0)
            y_ag = st.number_input("γ_água (kgf/m³)",       value=800.0)
            st.markdown("---")
            _grupo("💨 Vento — NBR 6123")
            H_tot = st.number_input("H total estr+equip (m)",  value=1.94)
            L_est = st.number_input("Largura proj. vento (m)", value=0.5)
            V_kmh = st.number_input("V₀ (km/h)",  value=150.0)
            S1 = st.number_input("S1", value=1.0)
            S2 = st.number_input("S2", value=0.88)
            S3 = st.number_input("S3", value=1.1)

        with c3:
            _grupo("⚡ Tracionamento de Cabos")
            Tcabo = st.number_input("Tração por cabo (kgf)",       value=0.0)
            Ncab  = st.number_input("Nº de cabos",                 value=0, min_value=0, step=1)
            Ang_t = st.number_input("Ângulo de tração (°)",        value=0.0)
            H_t   = st.number_input("Altura do tracionamento (m)", value=0.0,
                                    help="Distância vertical do ponto de ancoragem à base da sapata")
            F_ext = st.number_input("F_ext horizontal adicional (kgf)", value=0.0)

        submitted = st.form_submit_button("⚡ Calcular Sapata", type="primary", use_container_width=True)

    if not submitted:
        st.info("ℹ️ Preencha os dados e clique em **Calcular Sapata**.")
        return

    params = dict(Px=Px,Py=Py,Pz=Pz,Sx=Sx,Sy=Sy,Sz=Sz,NSPT=NSPT,fck=fck,
                  cobrimento_cm=cob,Peso_Estrutura_Equip=Peq,gamma_conc=gc,
                  Solo=Solo,y_agua=y_ag,H_total=H_tot,L_est_equip=L_est,
                  V_kmh=V_kmh,S1=S1,S2=S2,S3=S3,
                  Tcabo=Tcabo,Ncabos=int(Ncab),Angulo_tracao=Ang_t,
                  H_tracionamento=H_t,F_ext=F_ext)
    res = calcula_sapata(params)

    st.markdown("### 📊 Resultados")
    _metricas([
        ("σ_adm solo",   f"{res['oadm']:.2f} kgf/cm²"),
        ("Área base",    f"{res['Abase']:.2f} m²"),
        ("P total",      f"{res['Ptot']:.0f} kgf"),
        ("M total Y",    f"{res['Mtot_y']:.1f} kgf·m"),
        ("σ_sup",        f"{res['s_sup_k']:.4f} kgf/cm²"),
        ("Excentr. e",   f"{res['e']:.4f} m"),
    ])

    st.markdown("#### ✅ Verificações")
    r1, r2 = st.columns(2)
    with r1:
        _badge(res["exc_ok"],  f"Excentricidade e={res['e']:.4f} ≤ {res['e_lim']:.4f} m","Excentricidade NÃO ATENDIDA")
        _badge(res["t_sup_ok"],f"σ_sup={res['s_sup_k']:.4f} ≤ σ_adm={res['oadm']:.2f}","σ_sup > σ_adm")
        _badge(res["t_inf_ok"],f"σ_inf={res['s_inf_k']:.4f} ≥ 0","σ_inf < 0 (tração no solo)")
    with r2:
        _badge(res["cis_ok"],  f"Punção v={res['v']:.4f} ≤ τRd={res['trd']:.4f} kgf/cm²","Punção NÃO ATENDIDA")
        _badge(res["alt_ok"],  f"Altura Sz={res['Sz']:.3f} ≥ Hmin={res['Hmin']:.3f} m","Altura insuficiente")
        _badge(res["FS_v"]>=1.0,f"FS vertical = {res['FS_v']:.2f}","FS vertical < 1,0")

    st.markdown("#### 📐 Armaduras")
    a1,a2 = st.columns(2)
    a1.metric("As_x adotada", f"{res['Asad_x']:.3f} cm²/m", f"calc={res['As_x']:.3f} / mín={res['Asm_x']:.3f}")
    a2.metric("As_y adotada", f"{res['Asad_y']:.3f} cm²/m", f"calc={res['As_y']:.3f} / mín={res['Asm_y']:.3f}")

    import pandas as pd
    st.markdown("#### 📦 Lista de Materiais")
    lm = res["lista_materiais"]
    st.dataframe(pd.DataFrame([{"Item":k,"Valor":v} for k,v in lm.items()]),
                 use_container_width=True, hide_index=True)

    st.markdown("#### 📈 Distribuição de Tensões")
    st.plotly_chart(plot_sapata_tensoes(res), use_container_width=True)

    st.markdown("---")
    docx_bytes = generate_word_sapata(meta, params, res)
    nome = f"MC_Sapata_{meta['projeto'].replace(' ','_')}_R00.docx"
    st.download_button("📥 Baixar Relatório Word (.docx)", data=docx_bytes,
                       file_name=nome, mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       use_container_width=True)
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} — BK Engenharia v3.0")


# ═══════════════════════════════════════════════════════════════════════════════
# ABA 3 — SAPATA CORRIDA 2 PEDESTAIS  (tracionamento incluído)
# ═══════════════════════════════════════════════════════════════════════════════
def aba_sapata_corrida():
    st.markdown('<div class="section-title">🏗️ Sapata Corrida com 2 Pedestais</div>', unsafe_allow_html=True)
    meta = _sidebar_projeto("sc")

    with st.form("form_sapata_corrida"):
        c1, c2, c3 = st.columns(3)

        with c1:
            _grupo("📐 Geometria")
            Sx  = st.number_input("Sx sapata (m)",         value=1.60, step=0.1)
            Sy  = st.number_input("Sy sapata (m)",         value=1.60, step=0.1)
            Sz  = st.number_input("Sz sapata — altura (m)",value=0.50, step=0.05)
            Px  = st.number_input("Px pedestal (m)",       value=0.30, step=0.05)
            Py  = st.number_input("Py pedestal (m)",       value=1.30, step=0.05)
            Pz  = st.number_input("Pz pedestal — altura (m)",value=0.70,step=0.05)
            dee = st.number_input("Dist. eixo-eixo (m)",   value=0.80, step=0.05)

        with c2:
            _grupo("⚖️ Solo e Materiais")
            NSPT = st.number_input("SPT (NSPT)",           value=4.0, min_value=1.0, step=1.0)
            fck  = st.number_input("fck (MPa)",            value=25.0, step=5.0)
            cob  = st.number_input("Cobrimento (cm)",      value=4.0)
            gc   = st.number_input("γ_concreto (kgf/m³)",  value=2500.0)
            Peq  = st.number_input("Peso estr+equip (kgf)",value=430.0)
            Nb   = st.number_input("Nº de bases/equip.",   value=1, min_value=1, step=1)
            st.markdown("---")
            _grupo("💨 Vento — NBR 6123")
            H_estr= st.number_input("Altura estrutura (m)", value=1.85)
            A_v   = st.number_input("Área proj. vento (m²)",value=0.80)
            V_kmh = st.number_input("V₀ (km/h)",  value=150.0)
            S1 = st.number_input("S1", value=1.0)
            S2 = st.number_input("S2", value=0.88)
            S3 = st.number_input("S3", value=1.1)

        with c3:
            _grupo("⚡ Tracionamento de Cabos")
            st.info("ℹ️ Preencha se houver cabos ligados à estrutura (condutores, aterramentos, cabos de guarda etc.)")
            Tcabo = st.number_input("Tração por cabo (kgf)",       value=0.0,
                                    help="Força de tração em cada cabo conectado à estrutura")
            Ncab  = st.number_input("Nº de cabos",                 value=0, min_value=0, step=1)
            Ang_t = st.number_input("Ângulo de tração α (°)",      value=0.0,
                                    help="0° = horizontal; 90° = vertical (arrancamento)")
            H_t   = st.number_input("Altura do tracionamento (m)", value=0.0,
                                    help="Distância vertical do ponto de ancoragem dos cabos à base da sapata. "
                                         "Gera momento adicional M = Tc·sin(α)·H_t")
            st.markdown("---")
            st.markdown("""
**Como preencher:**
- `Tração/cabo` = tensão mecânica do cabo [kgf]
- `Nº cabos` = quantidade total na estrutura
- `Ângulo α` = 0° para cabos horizontais
- `Altura` = ponto de aplicação [m a partir da base]
""")

        submitted = st.form_submit_button("⚡ Calcular Sapata Corrida", type="primary", use_container_width=True)

    if not submitted:
        st.info("ℹ️ Preencha os dados e clique em **Calcular Sapata Corrida**.")
        return

    params = dict(Sx=Sx,Sy=Sy,Sz=Sz,Px=Px,Py=Py,Pz=Pz,d_eixo_eixo=dee,
                  NSPT=NSPT,fck=fck,cobrimento_cm=cob,gamma_conc=gc,
                  H_estrutura=H_estr,A_vento=A_v,
                  V_kmh=V_kmh,S1=S1,S2=S2,S3=S3,Nbases=int(Nb),Peso_equip=Peq,
                  Tcabo=Tcabo,Ncabos=int(Ncab),
                  Angulo_tracao_graus=Ang_t,H_tracionamento=H_t)
    res = calcula_sapata_corrida_duplo(params)

    st.markdown("### 📊 Resultados")
    _metricas([
        ("σ_adm solo",  f"{res['oadm']:.2f} kgf/cm²"),
        ("P total",     f"{res['Ptot']:.0f} kgf"),
        ("M_vento",     f"{res['Mvento']:.1f} kgf·m"),
        ("M_tração",    f"{res['McY']:.1f} kgf·m"),
        ("M_total",     f"{res['Mtot']:.1f} kgf·m"),
        ("Excentr. e",  f"{res['e']:.4f} m"),
    ])
    _metricas([
        ("σ_max",  f"{res['smax']/10000:.4f} kgf/cm²"),
        ("σ_min",  f"{res['smin']/10000:.4f} kgf/cm²"),
        ("V concreto", f"{res['Vtot']:.3f} m³"),
        ("Tc_total cabos", f"{res['Tc_tot']:.1f} kgf"),
        ("F_horiz total", f"{res['Fhoriz']:.1f} kgf"),
        ("Aço total", f"{res['lista_materiais']['aco_total_kg']:.2f} kg"),
    ])

    st.markdown("#### ✅ Verificações")
    r1, r2 = st.columns(2)
    with r1:
        _badge(res["exc_ok"],  f"Excentricidade e={res['e']:.4f} ≤ {res['e_lim']:.4f} m","Excentricidade NÃO ATENDIDA")
        _badge(res["tmax_ok"], f"σ_max={res['smax']/10000:.4f} ≤ σ_adm={res['oadm']:.2f} kgf/cm²","σ_max > σ_adm")
        _badge(res["tmin_ok"], f"σ_min={res['smin']/10000:.4f} ≥ 0","σ_min < 0 (tração no solo)")
    with r2:
        _badge(res["cis_ok"],  f"Cisalhamento v={res['v']:.4f} ≤ τRd={res['trd']:.4f} kgf/cm²","Cisalhamento NÃO ATENDIDO")
        _badge(res["alt_ok"],  f"Altura Sz={res['Sz']:.3f} ≥ Hmin={res['Hmin']:.3f} m","Altura insuficiente")

    if res["Tc_tot"] > 0:
        st.warning(f"⚡ **Tracionamento ativo:** Tc={res['Tc_tot']:.1f} kgf | "
                   f"McY={res['McY']:.1f} kgf·m | McX={res['McX']:.1f} kgf·m — "
                   f"incluídos no momento total ({res['Mtot']:.1f} kgf·m)")

    st.markdown("#### 📐 Armaduras")
    a1,a2 = st.columns(2)
    a1.metric("As_x adotada", f"{res['Asad_x']:.3f} cm²/m", f"calc={res['Asx']:.3f} / mín={res['Asm']:.3f}")
    a2.metric("As_y adotada", f"{res['Asad_y']:.3f} cm²/m", f"calc={res['Asy']:.3f} / mín={res['Asm']:.3f}")

    import pandas as pd
    st.markdown("#### 📦 Lista de Materiais")
    lm = res["lista_materiais"]
    st.dataframe(pd.DataFrame([{"Item":k,"Valor":v} for k,v in lm.items()]),
                 use_container_width=True, hide_index=True)

    st.markdown("#### 📈 Mapa de Tensões")
    st.plotly_chart(plot_sapata_corrida_tensoes(res), use_container_width=True)

    st.markdown("---")
    docx_bytes = generate_word_sapata_corrida(meta, params, res)
    nome = f"MC_SapataCorrida_{meta['projeto'].replace(' ','_')}_R00.docx"
    st.download_button("📥 Baixar Relatório Word (.docx)", data=docx_bytes,
                       file_name=nome, mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       use_container_width=True)
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} — BK Engenharia v3.0")


# ═══════════════════════════════════════════════════════════════════════════════
# ABA 4 — BASE / BACIA TRANSFORMADOR
# ═══════════════════════════════════════════════════════════════════════════════
def aba_trafo():
    st.markdown('<div class="section-title">⚡ Base e Bacia — Transformador de Potência</div>', unsafe_allow_html=True)
    meta = _sidebar_projeto("tr")

    with st.form("form_trafo"):
        c1, c2, c3 = st.columns(3)

        with c1:
            _grupo("🔌 Transformador")
            Ptr   = st.number_input("Peso trafo (tf)",         value=25.0, step=1.0)
            Voleo = st.number_input("Volume de óleo (litros)", value=5000.0, step=100.0)
            sadm_s= st.number_input("σ_adm superfície (kgf/cm²)", value=1.5)
            sadm_p= st.number_input("σ_adm profundidade (kgf/cm²)",value=3.0)
            prof  = st.number_input("Prof. escavação (m)",     value=1.0, step=0.1)
            st.markdown("---")
            _grupo("🧱 Radier Principal")
            Lr = st.number_input("L_radier (m)",   value=4.0, step=0.1)
            Wr = st.number_input("W_radier (m)",   value=3.0, step=0.1)
            Hr = st.number_input("H_radier (m)",   value=0.3, step=0.05)

        with c2:
            _grupo("🏛️ Pedestais (2×)")
            Lp  = st.number_input("L_pedestal (m)",  value=0.6, step=0.05)
            Wp  = st.number_input("W_pedestal (m)",  value=0.5, step=0.05)
            Hp  = st.number_input("H_pedestal (m)",  value=0.4, step=0.05)
            esp = st.number_input("Espaçamento entre pedestais (m)", value=1.5)
            st.markdown("---")
            _grupo("🛢️ Bacia de Contenção")
            Cb = st.number_input("Comprimento bacia (m)",value=4.5, step=0.1)
            Lb = st.number_input("Largura bacia (m)",    value=3.5, step=0.1)
            Ab = st.number_input("Altura bacia (m)",     value=0.5, step=0.05)

        with c3:
            _grupo("🪵 Materiais e Estacas")
            rho_b = st.number_input("ρ_brita (tf/m³)",     value=1.8)
            rho_c = st.number_input("ρ_concreto (tf/m³)",  value=2.5)
            de    = st.number_input("Ø estaca (m)",         value=0.3, step=0.05)
            pe    = st.number_input("Prof. estaca (m)",     value=8.0, step=0.5)
            ub    = st.checkbox("Usar blocos de coroamento", value=True)
            st.markdown("---")
            st.info("**Nota NBR 13231:2015**\nBacia verificada com critério normativo:\n\nV_útil ≥ **110%** × V_óleo")

        submitted = st.form_submit_button("⚡ Calcular Base/Bacia", type="primary", use_container_width=True)

    if not submitted:
        st.info("ℹ️ Preencha os dados e clique em **Calcular Base/Bacia**.")
        return

    params = dict(Peso_transformador_tf=Ptr,Volume_oleo_litros=Voleo,
                  sigma_adm_superficie=sadm_s,sigma_adm_profundidade=sadm_p,
                  profundidade_escavacao=prof,Densidade_brita_tf_m3=rho_b,
                  densidade_concreto_tf_m3=rho_c,L_radier_principal=Lr,
                  W_radier_principal=Wr,H_radier_principal=Hr,
                  L_pedestal=Lp,W_pedestal=Wp,H_pedestal=Hp,
                  espacamento_entre_pedestais=esp,Comprimento_bacia=Cb,
                  Largura_bacia=Lb,Altura_bacia=Ab,diametro_estaca=de,
                  profundidade_estaca=pe,usar_blocos=ub)
    res = calcula_base_bacia_trafo(params)

    st.markdown("### 📊 Resultados")
    _metricas([
        ("P_total",      f"{res['Ptot']:.2f} tf"),
        ("σ_médio",      f"{res['sigma_medio']:.4f} kgf/cm²"),
        ("σ_max pior",   f"{res['smax_p']:.4f} kgf/cm²"),
        ("V útil bacia", f"{res['Vu']:.2f} m³"),
        ("V requerido (NBR)",f"{res['target_nbr']:.2f} m³"),
        ("Tipo fundação", res['tipo']),
    ])

    st.markdown("#### ✅ Verificações — Casos de Carregamento")
    for c in res["casos"]:
        ok = c["status"]=="ATENDIDO"
        _badge(ok, f"{c['descricao']} — σ_max={c['sigma_max_kgfcm2']:.4f} kgf/cm²",
                   f"{c['descricao']} — σ_max={c['sigma_max_kgfcm2']:.4f} > σ_adm={sadm_s:.3f}")

    _badge(res["bacia_ok"],
           f"Bacia NBR 13231 — V_útil={res['Vu']:.2f} m³ ≥ {res['target_nbr']:.2f} m³ (110% V_óleo)",
           f"Bacia INSUFICIENTE — V_útil={res['Vu']:.2f} m³ < {res['target_nbr']:.2f} m³")

    if res["usar_e"]:
        st.warning(f"⚠️ Tensão excede σ_adm superfície → **Estacas necessárias**: "
                   f"{res['ne']} estacas Ø{de:.2f}m ({res['nl']}×{res['nc']}) | "
                   f"FS = {res['FS_e']:.2f}")

    st.markdown("#### 📈 Visualizações")
    g1, g2 = st.columns(2)
    with g1: st.plotly_chart(plot_tensoes_radier_trafo(res), use_container_width=True)
    with g2: st.plotly_chart(plot_arranjo_estacas(res), use_container_width=True)

    st.markdown("#### 🔩 Aço Total")
    import pandas as pd
    df_aco = pd.DataFrame([
        {"Componente":"Radier","Peso (kg)":f"{res['pa_rad']:.1f}"},
        {"Componente":"Pedestais","Peso (kg)":f"{res['pa_ped']:.1f}"},
        {"Componente":"Estacas","Peso (kg)":f"{res['pa_e']:.1f}"},
        {"Componente":"TOTAL","Peso (kg)":f"{res['pa_tot']:.1f}"},
    ])
    st.dataframe(df_aco, use_container_width=True, hide_index=True)

    st.markdown("---")
    docx_bytes = generate_word_trafo(meta, params, res)
    nome = f"MC_BaseTrafo_{meta['projeto'].replace(' ','_')}_R00.docx"
    st.download_button("📥 Baixar Relatório Word (.docx)", data=docx_bytes,
                       file_name=nome, mime="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                       use_container_width=True)
    st.caption(f"Memória gerada em {datetime.now().strftime('%d/%m/%Y %H:%M')} — BK Engenharia v3.0")


# ═══════════════════════════════════════════════════════════════════════════════
# MAIN
# ═══════════════════════════════════════════════════════════════════════════════
def main():
    st.set_page_config(
        page_title="BK Fundações v3.0",
        page_icon="🏗️",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    st.markdown(BK_CSS, unsafe_allow_html=True)

    # ── Cabeçalho ──────────────────────────────────────────────────────────────
    col_logo, col_title = st.columns([1, 5])
    with col_logo:
        st.markdown("""
        <div style="background:linear-gradient(135deg,#1565C0,#0D47A1);
             border-radius:12px;padding:14px 18px;text-align:center;margin-top:4px;">
          <span style="color:white;font-size:2rem;font-weight:900;letter-spacing:2px;">BK</span>
        </div>""", unsafe_allow_html=True)
    with col_title:
        st.markdown("""
        <div style="padding:2px 0 0 4px;">
          <div style="font-size:1.65rem;font-weight:800;color:#0D1B2A;line-height:1.1;">
            BK Fundações <span style="color:#1565C0;">v3.0</span>
          </div>
          <div style="font-size:0.85rem;color:#546E7A;margin-top:2px;">
            Cálculo de fundações para subestações elétricas  ·  
            NBR 6122:2022 &nbsp;|&nbsp; NBR 6118:2023 &nbsp;|&nbsp; NBR 6123:1988 &nbsp;|&nbsp; NBR 13231:2015
          </div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<hr style='border:none;border-top:2px solid #1565C0;margin:8px 0 16px;'>",
                unsafe_allow_html=True)

    # ── Abas ───────────────────────────────────────────────────────────────────
    tab1, tab2, tab3, tab4 = st.tabs([
        "🔩  Tubulão Curto",
        "🧱  Sapata Isolada",
        "🏗️  Sapata Corrida",
        "⚡  Base / Bacia Trafo",
    ])
    with tab1: aba_tubulao()
    with tab2: aba_sapata()
    with tab3: aba_sapata_corrida()
    with tab4: aba_trafo()

    # ── Rodapé ──────────────────────────────────────────────────────────────────
    st.markdown(
        '<div class="bk-footer">BK Engenharia e Tecnologia &nbsp;·&nbsp; BK Fundações v3.0 &nbsp;·&nbsp; '
        'Uso restrito a pré-dimensionamento &nbsp;·&nbsp; Verificação executiva obrigatória pelo Eng. Responsável</div>',
        unsafe_allow_html=True)

if __name__ == "__main__":
    main()
