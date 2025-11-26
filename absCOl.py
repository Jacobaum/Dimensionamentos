#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dimensionamento simplificado de uma coluna de absorção para remoção de H2S
de biogás com solução Fe/EDTA, em nível de TCC.

O código faz:
- Balanço de H2S (entrada/saída/removido)
- Consumo de Fe3+ e O2 para regeneração
- Vazão mínima e de projeto do solvente
- Cálculo de NOG (reativo: ln(y_in/y_out))
- Vazões molares de gás e líquido e inclinação da linha de operação
- Cálculo do diâmetro da coluna (a partir de uma velocidade alvo de gás)
- Cálculo da altura do leito empacotado (z = NOG * HOG do recheio)
- Queda de pressão total (usando ΔP/m alvo)
- Altura total da coluna (plenos, demister, etc.)
- Inventário total de solução no circuito
- Vazão de ar para regeneração da solução Fe/EDTA

OBS: Aqui NÃO estão implementadas correlações avançadas (kL, kG, flooding real).
Para TCC, esse nível já é aceitável, desde que fique claro que certas
propriedades são estimadas / valores típicos.
"""

from dataclasses import dataclass, asdict
import math
from typing import Dict, Dict as DictType


# ---------------------------------------------------------------------------
# 1. Dados de operação – ajuste aqui para o seu caso
# ---------------------------------------------------------------------------

@dataclass
class OperatingConditions:
    # Condições gerais
    P: float = 8.0e5        # Pa (8 bar abs)
    T: float = 308.15       # K (35 ºC)

    # Corrente gasosa (biogás)
    Vg_m3_h: float = 287.0  # m3/h
    ng_kmol_h: float = 89.62
    mg_kg_h: float = 2690.36
    rho_g: float = 9.3741   # kg/m3
    MW_g: float = 30.02     # kg/kmol

    # Composição de H2S (fração molar)
    y_in: float = 0.005       # 0,5%
    y_out: float = 0.000005   # 5 ppm

    # Solução Fe/EDTA (assumida semelhante à água, com correções)
    C_Fe3_mol_L: float = 0.4       # mol/L
    Vl_proj_m3_h: float = 2.5      # m3/h (vazão de projeto)
    rho_l: float = 1030.0          # kg/m3 (densidade solução Fe/EDTA)
    MW_l: float = 18.0             # kg/kmol (aprox. água)

    # Propriedades físicas estimadas (nível TCC)
    mu_g: float = 1.6e-5       # Pa·s (biogás a ~35°C)
    mu_l: float = 1.0e-3       # Pa·s (solução Fe/EDTA próxima da água)
    sigma_l: float = 0.065     # N/m (tensão superficial)
    D_H2S_aq: float = 1.7e-9   # m2/s (difusão H2S em água)

    # Tempo de residência alvo no circuito de solução
    tau_liq_h: float = 1.0     # 1 h = 60 min

    # Meta de eficiência de remoção de H2S
    eta: float = 0.999         # 99,9%

    # Fração molar de O2 no ar
    yO2_ar: float = 0.21       # ar seco ~21% O2


# ---------------------------------------------------------------------------
# 2. Dados dos recheios – os 4 do artigo
# ---------------------------------------------------------------------------

@dataclass
class Packing:
    name: str
    a_m2_m3: float          # área específica (m2/m3)
    eps: float              # fração de vazios
    Fp_m_inv: float         # packing factor (m^-1)
    HOG_m: float            # altura de uma unidade de gás (m, típico)
    # Parâmetros adicionais (do artigo) – não usados diretamente aqui:
    Ch: float = None
    Cp: float = None
    CL: float = None
    CV: float = None


def packings_from_article() -> DictType[str, Packing]:
    """
    Retorna um dicionário com os quatro recheios do artigo.
    Fp foi convertido de ft^-1 para m^-1 (multiplicado por 3,28084).
    HOG_m é um valor típico que você pode ajustar depois se quiser.
    """
    ft_to_m = 3.28084

    return {
        "Hiflow_50mm_metal": Packing(
            name="Hiflow_50mm_metal",
            a_m2_m3=92.0,
            eps=0.977,
            Fp_m_inv=52.0 * ft_to_m,
            HOG_m=1.0,       # chute típico
            Ch=0.876,
            Cp=0.421,
            CL=1.168,
            CV=0.408,
        ),
        "Pall_50mm_ceramico": Packing(
            name="Pall_50mm_ceramico",
            a_m2_m3=121.0,
            eps=0.783,
            Fp_m_inv=142.0 * ft_to_m,
            HOG_m=0.8,       # valor típico menor (mais área)
            Ch=1.335,
            Cp=0.662,
            CL=1.227,
            CV=0.415,
        ),
        "TopPak_50mm_metal": Packing(
            name="TopPak_50mm_metal",
            a_m2_m3=75.0,
            eps=0.980,
            Fp_m_inv=46.0 * ft_to_m,
            HOG_m=1.0,
            Ch=0.881,
            Cp=0.604,
            CL=1.326,
            CV=0.389,
        ),
        "VSP_25mm_metal": Packing(
            name="VSP_25mm_metal",
            a_m2_m3=205.0,
            eps=0.970,
            Fp_m_inv=105.0 * ft_to_m,
            HOG_m=0.6,       # recheio menor → HOG mais baixo
            Ch=1.369,
            Cp=0.782,
            CL=1.376,
            CV=0.405,
        ),
    }


# ---------------------------------------------------------------------------
# 3. Funções de cálculo de processo
# ---------------------------------------------------------------------------

def calc_h2s_balance(oc: OperatingConditions) -> Dict[str, float]:
    """
    Balanço de H2S + consumo de Fe3+ + O2 para regeneração.
    """
    # H2S removido (kmol/h)
    n_rem_kmol_h = oc.ng_kmol_h * (oc.y_in - oc.y_out)

    # NOG (reativo: equilíbrio "infinito" -> linha de equilíbrio ~eixo x)
    NOG = math.log(oc.y_in / oc.y_out)

    # Consumo estequiométrico de Fe3+ (2 mol Fe3+ / 1 mol H2S)
    n_Fe3_kmol_h = 2.0 * n_rem_kmol_h

    # Vazão mínima de solvente (m3/h), a partir de C_Fe3
    C_Fe3_mol_m3 = oc.C_Fe3_mol_L * 1000.0  # mol/m3
    Vl_min_m3_h = (n_Fe3_kmol_h * 1.0e3) / C_Fe3_mol_m3  # kmol -> mol

    # O2 mínimo para regeneração:
    # H2S + 1/2 O2 -> S0 + H2O → 0,5 mol O2 / 1 mol H2S
    n_O2_kmol_h = 0.5 * n_rem_kmol_h

    # Vazão de ar mínima (m3/h) a 1 atm, 25°C (≈298 K)
    R = 8.314  # J/mol/K
    T_ref = 298.15
    P_ref = 101325.0
    # Volume molar de gás ideal nas condições de referência:
    Vm_ref_m3_kmol = (R * T_ref / P_ref) * 1.0e3  # (m3/mol)*1000 -> m3/kmol

    V_O2_m3_h = n_O2_kmol_h * Vm_ref_m3_kmol
    V_ar_min_m3_h = V_O2_m3_h / oc.yO2_ar

    return {
        "n_rem_kmol_h": n_rem_kmol_h,
        "NOG": NOG,
        "n_Fe3_kmol_h": n_Fe3_kmol_h,
        "Vl_min_m3_h": Vl_min_m3_h,
        "n_O2_kmol_h": n_O2_kmol_h,
        "V_ar_min_m3_h": V_ar_min_m3_h,
    }


def gas_liquid_molar_flows(oc: OperatingConditions) -> Dict[str, float]:
    """
    Vazões molares de gás e líquido com base nas vazões volumétricas.
    CORRIGIDO: sem divisão por 1000 (kg / (kg/kmol) já dá kmol).
    """
    nG_kmol_h = oc.ng_kmol_h
    nL_kmol_h = oc.Vl_proj_m3_h * oc.rho_l / oc.MW_l  # kg/h -> kmol/h
    return {"nG_kmol_h": nG_kmol_h, "nL_kmol_h": nL_kmol_h}


def line_slope_and_xout(oc: OperatingConditions) -> Dict[str, float]:
    """
    Inclinação da linha de operação (L/G molar) e x_out no líquido.
    x_in ≈ 0 (solução regenerada).
    """
    flows = gas_liquid_molar_flows(oc)
    nG = flows["nG_kmol_h"]
    nL = flows["nL_kmol_h"]

    S = nL / nG  # L/G em base molar

    # Balanço de H2S: nG*y_in - nG*y_out = nL*x_out  (x_in ~ 0)
    n_rem = nG * (oc.y_in - oc.y_out)
    x_out = n_rem / nL

    return {"S": S, "x_out": x_out}


def column_diameter_from_velocity(Vg_m3_h: float, ug_target_m_s: float) -> Dict[str, float]:
    """
    Diâmetro da coluna a partir de uma velocidade superficial de gás alvo.
    """
    Vg_m3_s = Vg_m3_h / 3600.0
    Ac_m2 = Vg_m3_s / ug_target_m_s
    D_m = math.sqrt(4.0 * Ac_m2 / math.pi)
    return {"Vg_m3_s": Vg_m3_s, "Ac_m2": Ac_m2, "D_m": D_m}


def packing_height_and_dp(
    NOG: float,
    packing: Packing,
    dp_target_Pa_m: float = 392.0,
) -> Dict[str, float]:
    """
    Altura do leito empacotado e ΔP total, usando HOG típico e ΔP/m alvo.
    Em um projeto mais avançado, troque dp_target_Pa_m por uma correlação
    hidráulica real (GPDC, Billet-Schultes etc.).
    """
    z_m = NOG * packing.HOG_m
    dp_total_Pa = dp_target_Pa_m * z_m
    return {"z_m": z_m, "dp_total_Pa": dp_total_Pa}


def total_column_height(
    z_packing_m: float,
    h_plenum_inf_m: float = 0.5,
    h_suporte_m: float = 0.3,
    h_plenum_sup_m: float = 1.0,
    h_demister_m: float = 0.3,
) -> float:
    """
    Altura total aproximada da coluna, somando:
    - plenum inferior
    - suporte de recheio
    - leito empacotado
    - plenum superior
    - demister
    """
    H_total = h_plenum_inf_m + h_suporte_m + z_packing_m + h_plenum_sup_m + h_demister_m
    return H_total


def liquid_inventory(oc: OperatingConditions) -> Dict[str, float]:
    """
    Inventário de líquido no circuito (simples):
    V_total = Vl_proj * tau.
    """
    V_liq_total_m3 = oc.Vl_proj_m3_h * oc.tau_liq_h
    return {"V_liq_total_m3": V_liq_total_m3}


# ---------------------------------------------------------------------------
# 4. Função principal – executa todos os cálculos e imprime um resumo
# ---------------------------------------------------------------------------

def main():
    oc = OperatingConditions()
    packings = packings_from_article()

    print("=== DADOS DE OPERAÇÃO ===")
    for k, v in asdict(oc).items():
        print(f"{k:18s} = {v}")
    print()

    print("=== BALANÇO DE H2S E SOLVENTE ===")
    h2s = calc_h2s_balance(oc)
    for k, v in h2s.items():
        print(f"{k:18s} = {v:.6g}")

    print("\n=== LINHA DE OPERAÇÃO ===")
    lo = line_slope_and_xout(oc)
    print(f"S (L/G molar)     = {lo['S']:.6f}")
    print(f"x_out (mol/mol)   = {lo['x_out']:.6g}")

    print("\n=== DIÂMETRO DA COLUNA (UG ALVO = 1,4 m/s) ===")
    ug_target = 1.4  # m/s (igual ao da sua planilha)
    geom = column_diameter_from_velocity(oc.Vg_m3_h, ug_target)
    print(f"Vg (m3/s)         = {geom['Vg_m3_s']:.6f}")
    print(f"Área (m2)         = {geom['Ac_m2']:.6f}")
    print(f"Diâmetro (m)      = {geom['D_m']:.4f}")

    print("\n=== INVENTÁRIO DE SOLUÇÃO ===")
    inv = liquid_inventory(oc)
    print(f"V_liq_total (m3)  = {inv['V_liq_total_m3']:.3f}")

    print("\n=== AR PARA REGENERAÇÃO ===")
    print(f"Ar mínimo (m3/h)  = {h2s['V_ar_min_m3_h']:.3f}")

    print("\n=== COMPARAÇÃO ENTRE RECHEIOS DO ARTIGO ===")
    NOG = h2s["NOG"]
    for key, pk in packings.items():
        hd = packing_height_and_dp(NOG, pk, dp_target_Pa_m=392.0)
        H_total = total_column_height(hd["z_m"])

        print(f"\nRecheio: {pk.name}")
        print(f"  a (m2/m3)       = {pk.a_m2_m3}")
        print(f"  eps             = {pk.eps}")
        print(f"  HOG (m)         = {pk.HOG_m:.3f}")
        print(f"  z_packing (m)   = {hd['z_m']:.3f}")
        print(f"  ΔP_total (Pa)   = {hd['dp_total_Pa']:.1f}")
        print(f"  H_total (m)     = {H_total:.3f}")

    print("\n>>> FIM DO CÁLCULO (nível TCC).")


if __name__ == "__main__":
    main()
