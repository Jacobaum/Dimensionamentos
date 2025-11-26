#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dimensionamento simplificado de um tanque de sedimentação
para remoção de enxofre elementar (S0) da solução Fe/EDTA.

Entrada principal:
- n_rem_kmol_h: H2S removido na coluna (kmol/h)
- Q_L_m3_h: vazão de solução que entra no sedimentador (m3/h)

Parâmetros de projeto:
- v_overflow_m_h: taxa de aplicação superficial (m/h)
- t_res_h: tempo de detenção hidráulica desejado (h)
- L_W_ratio: razão comprimento/largura (L/W)

Saídas:
- produção de enxofre (kg/h, kg/d)
- área superficial A (m2)
- dimensões: L, W, H (m)
- volume do tanque (m3)
- carga de sólidos na superfície (kg/m2.d)
"""

from dataclasses import dataclass
import math


@dataclass
class SedimentationInputs:
    # Dados de processo
    n_rem_kmol_h: float = 0.447652   # H2S removido (kmol/h)
    Q_L_m3_h: float = 2.5           # vazão de solução (m3/h)

    # Propriedades do enxofre
    MW_S: float = 32.0              # kg/kmol

    # Parâmetros de projeto
    v_overflow_m_h: float = 0.7     # taxa de aplicação superficial (m/h)
    t_res_h: float = 1.0            # tempo de detenção desejado (h)
    L_W_ratio: float = 3.0          # razão L/W


def design_sedimentation_tank(inp: SedimentationInputs):
    # 1) Produção de enxofre
    m_S_kg_h = inp.n_rem_kmol_h * inp.MW_S          # kg/h
    m_S_kg_d = m_S_kg_h * 24.0                      # kg/dia

    # 2) Área superficial
    # A = Q / v_overflow
    A_m2 = inp.Q_L_m3_h / inp.v_overflow_m_h

    # 3) Dimensões L e W (retangular)
    W_m = math.sqrt(A_m2 / inp.L_W_ratio)
    L_m = inp.L_W_ratio * W_m

    # 4) Profundidade H a partir de tempo de detenção hidráulica
    # t_res = V / Q = A*H / Q  =>  H = Q * t_res / A
    H_m = inp.Q_L_m3_h * inp.t_res_h / A_m2
    V_tank_m3 = A_m2 * H_m

    # 5) Carga de sólidos na superfície (kg/m2.d)
    solids_loading_kg_m2_d = m_S_kg_d / A_m2

    results = {
        "m_S_kg_h": m_S_kg_h,
        "m_S_kg_d": m_S_kg_d,
        "A_m2": A_m2,
        "L_m": L_m,
        "W_m": W_m,
        "H_m": H_m,
        "V_tank_m3": V_tank_m3,
        "solids_loading_kg_m2_d": solids_loading_kg_m2_d,
    }
    return results


def main():
    inp = SedimentationInputs()  # usando os valores do seu caso
    res = design_sedimentation_tank(inp)

    print("=== DADOS DE ENTRADA DO SEDIMENTADOR ===")
    print(f"H2S removido (kmol/h)       = {inp.n_rem_kmol_h:.6f}")
    print(f"Vazão de solução Q_L (m3/h) = {inp.Q_L_m3_h:.3f}")
    print(f"Taxa superficial v_o (m/h)  = {inp.v_overflow_m_h:.3f}")
    print(f"Tempo de detenção t_res (h) = {inp.t_res_h:.3f}")
    print(f"Razão L/W                   = {inp.L_W_ratio:.3f}")

    print("\n=== RESULTADOS DO DIMENSIONAMENTO ===")
    print(f"Produção de S (kg/h)        = {res['m_S_kg_h']:.3f}")
    print(f"Produção de S (kg/d)        = {res['m_S_kg_d']:.3f}")
    print(f"Área superficial A (m2)     = {res['A_m2']:.3f}")
    print(f"Largura W (m)               = {res['W_m']:.3f}")
    print(f"Comprimento L (m)           = {res['L_m']:.3f}")
    print(f"Profundidade H (m)          = {res['H_m']:.3f}")
    print(f"Volume do tanque (m3)       = {res['V_tank_m3']:.3f}")
    print(f"Carga de sólidos (kg/m2.d)  = {res['solids_loading_kg_m2_d']:.3f}")


if __name__ == "__main__":
    main()
