#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Dimensionamento simplificado da coluna de regeneração da solução Fe/EDTA.

Hipóteses:
- A solução Fe/EDTA sai da coluna de absorção reduzida (Fe2+/EDTA)
  e deve ser reoxidada a Fe3+/EDTA em contracorrente com ar.
- A necessidade estequiométrica de O2 já foi calculada a partir
  da remoção de H2S na coluna de absorção.
- A reação é rápida e o dimensionamento é feito com base em:
    (i) fator de excesso de ar
   (ii) tempo de residência hidráulica da solução na coluna.

Saídas:
- Vazão de ar de projeto
- Velocidade superficial do ar na regeneração
- Altura de leito empacotado na regeneração
- Altura total da coluna de regeneração
"""

from dataclasses import dataclass, asdict
import math


@dataclass
class RegenInputs:
    # Dados do sistema (do caso da absorção)
    n_rem_kmol_h: float = 0.447652   # H2S removido (kmol/h)
    V_L_m3_h: float = 2.5            # vazão de solução Fe/EDTA (m3/h)

    # Estequiometria para regeneração (O2/H2S)
    # H2S + 1/2 O2 -> S0 + H2O -> 0,5 mol O2 / 1 mol H2S
    MW_O2: float = 32.0              # kg/kmol (não é essencial aqui, mas deixei)

    # Dados do ar
    yO2_ar: float = 0.21             # fração molar de O2 no ar
    T_ref_K: float = 298.15          # K (25 °C)
    P_ref_Pa: float = 101325.0       # Pa

    # Geometria da coluna (usar mesmo diâmetro da absorção)
    D_col_m: float = 0.2693          # m (diâmetro interno)
    h_plenum_inf_m: float = 0.5      # m
    h_suporte_m: float = 0.3         # m
    h_plenum_sup_m: float = 1.0      # m
    h_demister_m: float = 0.3        # m

    # Parâmetros de projeto
    fator_excesso_ar: float = 2.0    # fator de excesso de ar (2x o mínimo)
    tau_reg_h: float = 5.0 / 60.0    # tempo de residência na regeneração (h) = 5 min


def design_regeneration_column(inp: RegenInputs):
    # 1) O2 mínimo necessário (kmol/h)
    n_O2_min_kmol_h = 0.5 * inp.n_rem_kmol_h

    # 2) Vazão mínima de ar em kmol/h
    n_ar_min_kmol_h = n_O2_min_kmol_h / inp.yO2_ar

    # 3) Converter para m3/h às condições de referência (gás ideal)
    R = 8.314  # J/mol/K
    Vm_ref_m3_kmol = (R * inp.T_ref_K / inp.P_ref_Pa) * 1.0e3  # (m3/mol)*1000 -> m3/kmol

    V_ar_min_m3_h = n_ar_min_kmol_h * Vm_ref_m3_kmol

    # 4) Vazão de ar de projeto (com excesso)
    V_ar_proj_m3_h = inp.fator_excesso_ar * V_ar_min_m3_h

    # 5) Geometria: área da seção da coluna (m2)
    Ac_m2 = math.pi * (inp.D_col_m ** 2) / 4.0

    # 6) Velocidade superficial do gás na regeneração
    V_ar_proj_m3_s = V_ar_proj_m3_h / 3600.0
    u_g_reg_m_s = V_ar_proj_m3_s / Ac_m2

    # 7) Volume de líquido na coluna que garante o tempo de residência
    #    V_reg = Q_L * tau_reg
    V_reg_m3 = inp.V_L_m3_h * inp.tau_reg_h

    # 8) Altura de leito empacotado necessária:
    H_packing_reg_m = V_reg_m3 / Ac_m2

    # 9) Altura total da coluna (mesma lógica da absorção)
    H_total_reg_m = (
        inp.h_plenum_inf_m
        + inp.h_suporte_m
        + H_packing_reg_m
        + inp.h_plenum_sup_m
        + inp.h_demister_m
    )

    results = {
        "n_O2_min_kmol_h": n_O2_min_kmol_h,
        "n_ar_min_kmol_h": n_ar_min_kmol_h,
        "Vm_ref_m3_kmol": Vm_ref_m3_kmol,
        "V_ar_min_m3_h": V_ar_min_m3_h,
        "V_ar_proj_m3_h": V_ar_proj_m3_h,
        "Ac_m2": Ac_m2,
        "u_g_reg_m_s": u_g_reg_m_s,
        "V_reg_m3": V_reg_m3,
        "H_packing_reg_m": H_packing_reg_m,
        "H_total_reg_m": H_total_reg_m,
    }

    return results


def main():
    inp = RegenInputs()
    res = design_regeneration_column(inp)

    print("=== DADOS DE ENTRADA – REGENERAÇÃO ===")
    for k, v in asdict(inp).items():
        print(f"{k:22s} = {v}")

    print("\n=== RESULTADOS DO DIMENSIONAMENTO DA COLUNA DE REGENERAÇÃO ===")
    print(f"O2 mínimo (kmol/h)           = {res['n_O2_min_kmol_h']:.6f}")
    print(f"Ar mínimo (m3/h)             = {res['V_ar_min_m3_h']:.3f}")
    print(f"Ar de projeto (m3/h)         = {res['V_ar_proj_m3_h']:.3f}")
    print(f"Área da seção Ac (m2)        = {res['Ac_m2']:.5f}")
    print(f"Velocidade gás reg. (m/s)    = {res['u_g_reg_m_s']:.4f}")
    print(f"Volume líquido na coluna (m3)= {res['V_reg_m3']:.4f}")
    print(f"Altura de recheio H_p (m)    = {res['H_packing_reg_m']:.3f}")
    print(f"Altura total H_total (m)     = {res['H_total_reg_m']:.3f}")


if __name__ == "__main__":
    main()
