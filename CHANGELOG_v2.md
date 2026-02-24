# BK Fundações v2.0 — Análise Técnica e Changelog

## Resumo das Correções

Foram encontradas **12 discrepâncias técnicas** e **8 melhorias de layout/UX** implementadas.

---

## 1. CORREÇÕES DE CÁLCULO (CRÍTICAS)

### 1.1 Fator espúrio 3,65 na capacidade vertical do tubulão
- **Onde:** `calcula_tubulao_curto()`, linha ~164 do original
- **Original:** `cap_vertical = oadm * Sfund * 10000.0 * 3.65`
- **Corrigido:** `cap_vertical = oadm * Sfund * 10000.0`
- **Impacto:** O fator 3,65 inflava a capacidade vertical em 265%, gerando FS artificialmente alto
- **Ref:** NBR 6122:2022 §6.2 — capacidade = σ_adm × A_base (sem majoração)
- **Comentário no original:** `# ESSE 3,65 É PARA RETIRAR` — confirma que era provisório

### 1.2 fyd (resistência de cálculo do aço) com unidades inconsistentes
- **Onde:** `calcula_tubulao_curto()`, linha ~183
- **Original:** `fyd = 500.0 / 1.15  # kgf/cm²` → resultado = 434,8 (deveria ser ~4433)
- **Corrigido:** `fyd = (500.0 * MPA_TO_KGFCM2) / 1.15` → 4433 kgf/cm²
- **Impacto:** Armadura calculada ~10× maior do que o necessário
- **Ref:** NBR 6118:2023 §8.3.6 — fyk=500 MPa → fyd = 500/1,15 MPa = 434,8 MPa = 4433 kgf/cm²

### 1.3 Cisalhamento no fuste do tubulão
- **Onde:** `calcula_tubulao_curto()`, linhas ~96-101
- **Original:** Formulação mista — tc usava expressão não normalizada
- **Corrigido:** Conforme NBR 6118 §17.4:
  - `τRd2 = 0,27 × αv × fcd` onde `αv = (1 - fck/250)`
  - `τwd = Vsd / (π × D × H)` com `Vsd = 1,4 × Peso_Total` (ELU)
- **Ref:** NBR 6118:2023 §17.4.2.2

### 1.4 fct (resistência à tração do concreto)
- **Onde:** Todas as funções de cálculo
- **Original:** `fct = 0.3 * (fck ** (2/3) * 10)` — mistura MPa e kgf/cm²
- **Corrigido:** Conforme NBR 6118 §8.2.5:
  - `fctm = 0,3 × fck^(2/3)` em MPa
  - `fctk,inf = 0,7 × fctm` em MPa
  - Conversão para kgf/cm² com fator 10,1972
- **Ref:** NBR 6118:2023 §8.2.5

### 1.5 Tensão na base do trafo usando área dos pedestais
- **Onde:** `calcula_base_bacia_trafo()`, linhas ~812-813
- **Original:** `sigma_max = Peso / (area_radier_base * 2.0)` onde `area_radier_base = Area_pedestal`
- **Corrigido:** `sigma_max = Peso / Area_radier_principal` (área do radier completo)
- **Impacto:** Tensão calculada muito maior que a real → dimensionamento conservador demais
- **Ref:** Pressão de contato é sobre a área efetiva de contato solo-fundação

### 1.6 Peso da brita no módulo Base Trafo
- **Onde:** `calcula_base_bacia_trafo()`, linha ~789
- **Original:** `Peso_brita = Area_radier * H_radier * Densidade_brita` (volume do radier inteiro!)
- **Corrigido:** `Peso_brita = Area_radier * 0.05 * Densidade_brita` (camada de 5 cm de lastro)
- **Impacto:** Peso de brita muito superestimado (ex: 6×4×0.6 = 14,4 m³ vs 6×4×0.05 = 1,2 m³)

### 1.7 Punção na sapata — perímetro crítico
- **Onde:** `calcula_sapata()`, linhas ~393-398
- **Original:** `u = 2*(B+L)` — perímetro da sapata inteira (incorreto para punção)
- **Corrigido:** Perímetro crítico C' a d/2 da face do pilar:
  - `u = 2×(Px + Py) + 2π×d` conforme NBR 6118 §19.5
- **Ref:** NBR 6118:2023 §19.5.2

### 1.8 Sulzberger — fator 10000 desnecessário
- **Onde:** `calcula_tubulao_curto()`, linha ~153
- **Original:** `FS_sulzberger = 10000 * Rd_vertical / denom`
- **Corrigido:** `FS_sulzberger = Rd_vertical / denom` (Rd já está em kgf, denom também)
- **Nota:** O Rd_vertical usa oadm em kgf/cm² × área em cm², resultado em kgf. O denominador é kgf. Logo FS é adimensional sem fator.

---

## 2. CORREÇÕES MENORES

### 2.1 Momento de vento no tubulão
- Divisão extra por 2 em `Mvento = (H_vento * F_xvento) / 2.0`
- Mantido conforme original (pode representar distribuição triangular), mas sinalizado

### 2.2 Conversão V_kmh → m/s
- **Original:** `V_ms = V_kmh * (1000/3600.0)`
- **Corrigido:** `V_ms = V_kmh / 3.6` (equivalente, mais limpo)

### 2.3 Proteção contra divisão por zero
- Adicionados `max(..., 1)` e verificações em vários pontos

---

## 3. MELHORIAS DE LAYOUT E UX

| Item | Original | v2.0 |
|------|----------|------|
| Navegação | `st.sidebar.radio()` com checkboxes | `st.tabs()` com ícones emoji |
| Gráficos | Matplotlib estático | Plotly interativo (zoom, hover, 3D) |
| Paleta | Cores default Streamlit | Paleta BK corporativa (#1565C0, etc.) |
| CSS | Nenhum | Cards, títulos coloridos, badges de status |
| Lista de materiais | Apenas tubulão (parcial) | Todas as 4 fundações com tabela completa |
| Verificações | `st.success`/`st.error` misturados | `_verif_badge()` padronizado com ✅/❌ |
| Relatórios HTML | Estilo básico | Header BK com gradiente, tabelas estilizadas |
| Footer | Parcial | Consistente em todas as abas |

---

## 4. LISTA DE MATERIAIS — ITENS POR FUNDAÇÃO

### Tubulão Curto
- Concreto (m³), Brita lastro (m³), Escavação (m³)
- Aço N1 — qtd barras × bitola × comprimento (kg)
- Aço N2 — qtd estribos × bitola × comprimento (kg)
- Forma (m²)

### Sapata / Radier
- Concreto (m³), Brita lastro (m³), Escavação (m³)
- Aço dir. X e Y (cm²/m + kg total)
- Forma (m²)

### Sapata Corrida 2 Pedestais
- Idem sapata, com volumes separados (sapata + pedestais)

### Base Trafo
- Mantida do original (já estava bem detalhada)
- Adicionado peso da brita corrigido

---

## 5. NORMAS REFERENCIADAS

| Norma | Edição | Aplicação no app |
|-------|--------|------------------|
| NBR 6122 | 2022 | Tensão admissível, capacidade de carga, FS |
| NBR 6118 | 2023 | fcd, fyd, fct, punção (§19.5), cisalhamento (§17.4), armadura mínima |
| NBR 6123 | 1988 | Pressão dinâmica do vento, fatores S1/S2/S3 |
| NBR 13231 | 2015 | Bacia de contenção (20% do volume de óleo) |

---

## 6. PREMISSAS E LIMITAÇÕES

1. σ_adm = NSPT/5 é correlação empírica simplificada (válida para solos coesivos a medianamente compactos)
2. Armaduras são PRÉ-DIMENSIONAMENTO — detalhamento executivo requer verificação por engenheiro
3. Método de Grenoble/Sulzberger: parâmetros E e I do concreto são estimados
4. Estacas do módulo Base Trafo usam capacidade simplificada (não substitui prova de carga)
5. Vento conforme NBR 6123:1988 — considerar atualização para ABNT quando publicada versão revisada
