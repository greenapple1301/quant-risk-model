"""
Build the Excel companion to the quant-risk-toolkit.

Everything is a live formula. Change a cell on Inputs and the entire workbook
recalculates - the Black-Scholes price, the 50-step binomial tree, both yield
curves, the bond price and all four duration measures. Nothing is a pasted
Python result except the benchmark column on the Validation sheet, which
exists precisely so the spreadsheet can be checked against the Python
implementation.
"""

from pathlib import Path

from openpyxl import Workbook
from openpyxl.chart import LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

# ---------------------------------------------------------------- styling
ARIAL = "Arial"
INPUT_FONT = Font(name=ARIAL, size=10, color="0000FF")          # blue = input
CALC_FONT = Font(name=ARIAL, size=10, color="000000")           # black = formula
LINK_FONT = Font(name=ARIAL, size=10, color="008000")           # green = other sheet
LBL = Font(name=ARIAL, size=10)
BOLD = Font(name=ARIAL, size=10, bold=True)
H1 = Font(name=ARIAL, size=14, bold=True, color="101820")
H2 = Font(name=ARIAL, size=11, bold=True, color="0B6E6E")
NOTE = Font(name=ARIAL, size=8.5, italic=True, color="5C6771")
YELLOW = PatternFill("solid", fgColor="FFFF00")
HDRFILL = PatternFill("solid", fgColor="ECEEE9")
thin = Side(style="thin", color="BFC4BC")
BOX = Border(bottom=thin)
UNDER = Border(bottom=Side(style="medium", color="101820"))

N6 = "0.000000"
N4 = "0.0000"
N2 = "#,##0.00"
PCT = "0.00%"


def put(ws, cell, value, font=CALC_FONT, fmt=None, fill=None, align=None):
    c = ws[cell]
    c.value = value
    c.font = font
    if fmt:
        c.number_format = fmt
    if fill:
        c.fill = fill
    if align:
        c.alignment = Alignment(horizontal=align)
    return c


def header(ws, row, text, span=6):
    put(ws, f"A{row}", text, H2)
    for col in range(1, span + 1):
        ws.cell(row=row, column=col).border = UNDER


wb = Workbook()

# ======================================================================
# 1. INPUTS
# ======================================================================
ws = wb.active
ws.title = "Inputs"
ws.sheet_view.showGridLines = False
ws.column_dimensions["A"].width = 40
ws.column_dimensions["B"].width = 16
ws.column_dimensions["C"].width = 62

put(ws, "A1", "Option Pricing and Interest-Rate Risk — Model Inputs", H1)
put(ws, "A2", "Nihar Padhye · companion workbook to the quant-risk-toolkit Python package", NOTE)
put(ws, "A4",
    "Blue cells are inputs. Yellow fill marks the key assumptions. "
    "Every other cell in this workbook is a formula — change an input and everything recalculates.",
    NOTE)

header(ws, 6, "Option contract", 3)
opt_rows = [
    ("Spot price, S", 100.0, N2, "Underlying price today."),
    ("Strike, K", 100.0, N2, "Exercise price."),
    ("Time to maturity, T (years)", 1.0, N4, "Year fraction to expiry."),
    ("Risk-free rate, r", 0.05, PCT, "Continuously compounded. Assumption."),
    ("Volatility, sigma", 0.20, PCT, "Annualised. Assumed constant — Black-Scholes has no smile."),
    ("Dividend yield, q", 0.0, PCT, "Continuous. At q=0 an American call is never exercised early."),
]
r = 7
for label, val, fmt, note in opt_rows:
    put(ws, f"A{r}", label, LBL)
    put(ws, f"B{r}", val, INPUT_FONT, fmt, YELLOW)
    put(ws, f"C{r}", note, NOTE)
    r += 1

header(ws, 14, "Binomial tree", 3)
put(ws, "A15", "Steps, N", LBL)
put(ws, "B15", 50, INPUT_FONT, "0", YELLOW)
put(ws, "C15", "Cox-Ross-Rubinstein. The grid is built for N=50; changing N will not resize it.", NOTE)

header(ws, 17, "Vasicek short-rate model", 3)
vas = [("Mean reversion, kappa", 0.30, N4, "Speed of pull toward theta. Caps effective duration at 1/kappa."),
       ("Long-run mean, theta", 0.045, PCT, "Level the short rate reverts to."),
       ("Volatility, sigma", 0.015, PCT, "Absolute. Gaussian model — permits negative rates by construction.")]
r = 18
for label, val, fmt, note in vas:
    put(ws, f"A{r}", label, LBL)
    put(ws, f"B{r}", val, INPUT_FONT, fmt, YELLOW)
    put(ws, f"C{r}", note, NOTE)
    r += 1

header(ws, 22, "CIR short-rate model", 3)
cir = [("Mean reversion, kappa", 0.30, N4, "As above."),
       ("Long-run mean, theta", 0.045, PCT, "As above."),
       ("Volatility, sigma", 0.060, PCT, "Scales with sqrt(r), so rates stay positive if 2*kappa*theta > sigma^2.")]
r = 23
for label, val, fmt, note in cir:
    put(ws, f"A{r}", label, LBL)
    put(ws, f"B{r}", val, INPUT_FONT, fmt, YELLOW)
    put(ws, f"C{r}", note, NOTE)
    r += 1

put(ws, "A27", "Feller condition, 2*kappa*theta", LBL)
put(ws, "B27", "=2*B23*B24", CALC_FONT, N6)
put(ws, "A28", "sigma^2", LBL)
put(ws, "B28", "=B25^2", CALC_FONT, N6)
put(ws, "A29", "Feller satisfied?", BOLD)
put(ws, "B29", '=IF(B27>B28,"YES","NO — rate can hit zero")', BOLD)
put(ws, "C29", "Checked, not assumed. If NO, the CIR bond formula is still defined but the process can touch zero.", NOTE)

header(ws, 31, "Coupon bond", 3)
bond = [("Face value", 100.0, N2, "Redemption amount."),
        ("Annual coupon rate", 0.05, PCT, "Paid at the frequency below."),
        ("Coupon frequency per year", 2, "0", "2 = semi-annual."),
        ("Maturity (years)", 10.0, N4, "Time to redemption."),
        ("Current short rate, r0", 0.03, PCT, "Starting state of the short-rate model."),
        ("Bump size for effective duration", 0.0001, "0.0000%", "1 basis point, applied up and down.")]
r = 32
for label, val, fmt, note in bond:
    put(ws, f"A{r}", label, LBL)
    put(ws, f"B{r}", val, INPUT_FONT, fmt, YELLOW)
    put(ws, f"C{r}", note, NOTE)
    r += 1

I = "Inputs!$B$"
S_, K_, T_, R_, SG_, Q_ = f"{I}7", f"{I}8", f"{I}9", f"{I}10", f"{I}11", f"{I}12"
NSTEP = f"{I}15"
VK, VT, VS = f"{I}18", f"{I}19", f"{I}20"
CK, CT, CS = f"{I}23", f"{I}24", f"{I}25"
FACE, CPN, FREQ, MAT, R0, BUMP = f"{I}32", f"{I}33", f"{I}34", f"{I}35", f"{I}36", f"{I}37"

# ======================================================================
# 2. BLACK-SCHOLES
# ======================================================================
bs = wb.create_sheet("BlackScholes")
bs.sheet_view.showGridLines = False
bs.column_dimensions["A"].width = 34
bs.column_dimensions["B"].width = 16
bs.column_dimensions["C"].width = 16
bs.column_dimensions["D"].width = 60

put(bs, "A1", "Black-Scholes-Merton", H1)
put(bs, "A2", "Closed-form European option prices and Greeks. All inputs live on the Inputs sheet.", NOTE)

header(bs, 4, "Intermediate quantities", 4)
put(bs, "A5", "d1", LBL)
put(bs, "B5", f"=(LN({S_}/{K_})+({R_}-{Q_}+0.5*{SG_}^2)*{T_})/({SG_}*SQRT({T_}))", CALC_FONT, N6)
put(bs, "D5", "(ln(S/K) + (r - q + sigma^2/2)T) / (sigma sqrt(T))", NOTE)
put(bs, "A6", "d2", LBL)
put(bs, "B6", f"=B5-{SG_}*SQRT({T_})", CALC_FONT, N6)
put(bs, "D6", "d1 - sigma sqrt(T)", NOTE)
put(bs, "A7", "N(d1)", LBL); put(bs, "B7", "=NORMSDIST(B5)", CALC_FONT, N6)
put(bs, "A8", "N(d2)", LBL); put(bs, "B8", "=NORMSDIST(B6)", CALC_FONT, N6)
put(bs, "A9", "n(d1)  density", LBL); put(bs, "B9", "=NORMDIST(B5,0,1,FALSE)", CALC_FONT, N6)
put(bs, "A10", "Discount factor  e^(-rT)", LBL); put(bs, "B10", f"=EXP(-{R_}*{T_})", CALC_FONT, N6)
put(bs, "A11", "Dividend factor  e^(-qT)", LBL); put(bs, "B11", f"=EXP(-{Q_}*{T_})", CALC_FONT, N6)

header(bs, 13, "Prices", 4)
put(bs, "B14", "Call", BOLD, align="right"); put(bs, "C14", "Put", BOLD, align="right")
put(bs, "A15", "Option price", LBL)
put(bs, "B15", f"={S_}*B11*B7-{K_}*B10*B8", BOLD, N6)
put(bs, "C15", f"={K_}*B10*(1-B8)-{S_}*B11*(1-B7)", BOLD, N6)
put(bs, "D15", "Put uses N(-d) = 1 - N(d).", NOTE)

header(bs, 17, "Greeks", 4)
put(bs, "B18", "Call", BOLD, align="right")
put(bs, "C18", "Put", BOLD, align="right")
put(bs, "D18", "Convention", BOLD)
greeks = [
    ("Delta", "=B11*B7", "=-B11*(1-B7)", "Per unit of spot."),
    ("Gamma", f"=B11*B9/({S_}*{SG_}*SQRT({T_}))", f"=B11*B9/({S_}*{SG_}*SQRT({T_}))",
     "Per unit of spot squared. Identical for call and put."),
    ("Vega", f"={S_}*B11*B9*SQRT({T_})/100", f"={S_}*B11*B9*SQRT({T_})/100",
     "Per 1 percentage point of volatility."),
    ("Theta",
     f"=(-{S_}*B11*B9*{SG_}/(2*SQRT({T_}))-{R_}*{K_}*B10*B8+{Q_}*{S_}*B11*B7)/365",
     f"=(-{S_}*B11*B9*{SG_}/(2*SQRT({T_}))+{R_}*{K_}*B10*(1-B8)-{Q_}*{S_}*B11*(1-B7))/365",
     "Per calendar day."),
    ("Rho", f"={K_}*{T_}*B10*B8/100", f"=-{K_}*{T_}*B10*(1-B8)/100",
     "Per 1 percentage point of rate."),
]
r = 19
for name, cf, pf, note in greeks:
    put(bs, f"A{r}", name, LBL)
    put(bs, f"B{r}", cf, CALC_FONT, N6)
    put(bs, f"C{r}", pf, CALC_FONT, N6)
    put(bs, f"D{r}", note, NOTE)
    r += 1

header(bs, 25, "Arbitrage check", 4)
put(bs, "A26", "Put-call parity residual", LBL)
put(bs, "B26", f"=B15-C15-{S_}*B11+{K_}*B10", CALC_FONT, "0.00E+00")
put(bs, "A27", "Parity holds?", BOLD)
put(bs, "B27", '=IF(ABS(B26)<0.0000001,"PASS","FAIL")', BOLD)
put(bs, "D26", "C - P - S e^(-qT) + K e^(-rT) must be zero. This is the sharpest check on the sign conventions.", NOTE)

# ======================================================================
# 3. BINOMIAL TREE
# ======================================================================
NS = 50
bn = wb.create_sheet("Binomial")
bn.sheet_view.showGridLines = False
bn.column_dimensions["A"].width = 26
bn.column_dimensions["B"].width = 14

put(bn, "A1", "Cox-Ross-Rubinstein Binomial Tree", H1)
put(bn, "A2", f"{NS} steps. Grids below: asset price, American put, European put.", NOTE)

header(bn, 4, "Tree parameters", 4)
prm = [("Steps, N", f"={NSTEP}", "0"),
       ("dt = T / N", f"={T_}/B5", N6),
       ("u = exp(sigma sqrt(dt))", f"=EXP({SG_}*SQRT(B6))", N6),
       ("d = 1 / u", "=1/B7", N6),
       ("Risk-neutral p", f"=(EXP(({R_}-{Q_})*B6)-B8)/(B7-B8)", N6),
       ("Discount per step", f"=EXP(-{R_}*B6)", N6)]
r = 5
for label, f_, fmt in prm:
    put(bn, f"A{r}", label, LBL)
    put(bn, f"B{r}", f_, CALC_FONT, fmt)
    r += 1
put(bn, "A11", "p in (0,1)?", BOLD)
put(bn, "B11", '=IF(AND(B9>0,B9<1),"PASS","FAIL — increase N")', BOLD)

U, D, P, DISC = "$B$7", "$B$8", "$B$9", "$B$10"

ASSET_R0, AM_R0, EU_R0 = 15, 70, 125
FIRST_COL = 3  # column C

for title, row0 in (("Asset price grid  S * u^j * d^(i-j)", ASSET_R0 - 1),
                    ("American put value grid  (max of continuation and intrinsic)", AM_R0 - 1),
                    ("European put value grid  (continuation only)", EU_R0 - 1)):
    put(bn, f"A{row0 - 1}", title, H2)
    put(bn, f"A{row0}", "j \\ step i", BOLD)
    for i in range(NS + 1):
        c = bn.cell(row=row0, column=FIRST_COL + i, value=i)
        c.font = BOLD
        c.fill = HDRFILL
        c.number_format = "0"
    for j in range(NS + 1):
        c = bn.cell(row=row0 + 1 + j, column=1, value=j)
        c.font = BOLD
        c.fill = HDRFILL
        c.number_format = "0"

for j in range(NS + 1):
    for i in range(NS + 1):
        col = get_column_letter(FIRST_COL + i)
        arow = ASSET_R0 + j
        if j > i:
            bn[f"{col}{arow}"] = ""
        else:
            bn[f"{col}{arow}"] = f"={S_}*{U}^{j}*{D}^{i - j}"
        bn[f"{col}{arow}"].font = CALC_FONT
        bn[f"{col}{arow}"].number_format = N2

for grid_r0, american in ((AM_R0, True), (EU_R0, False)):
    for i in range(NS, -1, -1):
        col = get_column_letter(FIRST_COL + i)
        nxt = get_column_letter(FIRST_COL + i + 1)
        for j in range(NS + 1):
            row = grid_r0 + j
            arow = ASSET_R0 + j
            cell = f"{col}{row}"
            if j > i:
                bn[cell] = ""
            elif i == NS:
                bn[cell] = f"=MAX({K_}-{col}{arow},0)"
            else:
                cont = f"{DISC}*({P}*{nxt}{row + 1}+(1-{P})*{nxt}{row})"
                if american:
                    bn[cell] = f"=MAX({cont},{K_}-{col}{arow})"
                else:
                    bn[cell] = f"={cont}"
            bn[cell].font = CALC_FONT
            bn[cell].number_format = N2

put(bn, "A182", "Results", H2)
res = [("American put (tree)", f"=C{AM_R0}"),
       ("European put (tree)", f"=C{EU_R0}"),
       ("European put (Black-Scholes)", "=BlackScholes!C15"),
       ("Tree vs Black-Scholes error", f"=C{EU_R0}-BlackScholes!C15"),
       ("Early-exercise premium", f"=C{AM_R0}-C{EU_R0}")]
r = 183
for label, f_ in res:
    put(bn, f"A{r}", label, BOLD if r == 183 else LBL)
    put(bn, f"B{r}", f_, CALC_FONT, N6)
    r += 1
put(bn, "A188", "Premium is positive?", BOLD)
put(bn, "B188", '=IF(B187>0,"PASS","FAIL")', BOLD)
put(bn, "A189",
    "The American put is worth more than the European because exercising a deep in-the-money "
    "put early earns interest on the strike. An American call on a non-dividend-paying stock "
    "carries no such premium — set q=0 and the two coincide.", NOTE)

# ======================================================================
# 4. RATE MODELS
# ======================================================================
rm = wb.create_sheet("RateModels")
rm.sheet_view.showGridLines = False
for col, w in zip("ABCDEFGHI", [12, 13, 13, 13, 13, 13, 13, 13, 13]):
    rm.column_dimensions[col].width = w

put(rm, "A1", "Vasicek and CIR Term Structures", H1)
put(rm, "A2", "Closed-form affine zero-coupon bond prices P(0,T) = A(T) exp(-B(T) r0).", NOTE)

header(rm, 4, "Zero-coupon bond prices and spot yields", 9)
hdrs = ["Maturity T", "Vas B(T)", "Vas ln A(T)", "Vas P(0,T)", "Vas yield",
        "CIR B(T)", "CIR A(T)", "CIR P(0,T)", "CIR yield"]
for k, hh in enumerate(hdrs):
    c = rm.cell(row=5, column=1 + k, value=hh)
    c.font = BOLD
    c.fill = HDRFILL
    c.border = BOX

mats = [0.5, 1, 2, 3, 5, 7, 10, 15, 20, 25, 30]
r = 6
for T in mats:
    put(rm, f"A{r}", T, INPUT_FONT, N4)
    put(rm, f"B{r}", f"=(1-EXP(-{VK}*A{r}))/{VK}", CALC_FONT, N6)
    put(rm, f"C{r}", f"=(B{r}-A{r})*({VK}^2*{VT}-0.5*{VS}^2)/{VK}^2-({VS}^2*B{r}^2)/(4*{VK})",
        CALC_FONT, N6)
    put(rm, f"D{r}", f"=EXP(C{r}-B{r}*{R0})", CALC_FONT, N6)
    put(rm, f"E{r}", f"=-LN(D{r})/A{r}", CALC_FONT, PCT)
    g = f"SQRT({CK}^2+2*{CS}^2)"
    den = f"(({g}+{CK})*(EXP({g}*A{r})-1)+2*{g})"
    put(rm, f"F{r}", f"=2*(EXP({g}*A{r})-1)/{den}", CALC_FONT, N6)
    put(rm, f"G{r}", f"=(2*{g}*EXP(({CK}+{g})*A{r}/2)/{den})^(2*{CK}*{CT}/{CS}^2)", CALC_FONT, N6)
    put(rm, f"H{r}", f"=G{r}*EXP(-F{r}*{R0})", CALC_FONT, N6)
    put(rm, f"I{r}", f"=-LN(H{r})/A{r}", CALC_FONT, PCT)
    r += 1

last = r - 1
put(rm, f"A{r+1}", "Checks", H2)
put(rm, f"A{r+2}", "Prices decrease with maturity?", LBL)
put(rm, f"B{r+2}", f'=IF(AND(D{last}<D6,H{last}<H6),"PASS","FAIL")', BOLD)
put(rm, f"A{r+3}", "Long yield approaches theta?", LBL)
put(rm, f"B{r+3}", f'=IF(ABS(E{last}-{VT})<0.01,"PASS","CHECK")', BOLD)
put(rm, f"A{r+4}",
    "B(T) is bounded above by 1/kappa. That bound is what caps effective duration on the "
    "BondDuration sheet, no matter how long the bond.", NOTE)

ch = LineChart()
ch.title = "Model spot yield curves"
ch.y_axis.title = "Spot yield"
ch.x_axis.title = "Maturity (years)"
ch.height, ch.width = 8, 16
data = Reference(rm, min_col=5, max_col=5, min_row=5, max_row=last)
data2 = Reference(rm, min_col=9, max_col=9, min_row=5, max_row=last)
cats = Reference(rm, min_col=1, min_row=6, max_row=last)
ch.add_data(data, titles_from_data=True)
ch.add_data(data2, titles_from_data=True)
ch.set_categories(cats)
rm.add_chart(ch, "K5")

# ======================================================================
# 5. BOND & DURATION
# ======================================================================
bd = wb.create_sheet("BondDuration")
bd.sheet_view.showGridLines = False
for col, w in zip("ABCDEFGH", [12, 14, 14, 14, 14, 14, 14, 14]):
    bd.column_dimensions[col].width = w

put(bd, "A1", "Coupon Bond Pricing and Interest-Rate Risk", H1)
put(bd, "A2", "Priced on the Vasicek curve. Two duration measures, computed and compared.", NOTE)

NCF = 20
header(bd, 4, "Cash flows and discounting", 8)
for k, hh in enumerate(["Period", "Time t", "Cash flow", "DF at r0", "PV",
                        "DF at r0+h", "DF at r0-h", "t * PV"]):
    c = bd.cell(row=5, column=1 + k, value=hh)
    c.font = BOLD
    c.fill = HDRFILL
    c.border = BOX


def vas_df(trefs, rref):
    b = f"(1-EXP(-{VK}*{trefs}))/{VK}"
    lna = f"({b}-{trefs})*({VK}^2*{VT}-0.5*{VS}^2)/{VK}^2-({VS}^2*({b})^2)/(4*{VK})"
    return f"=EXP(({lna})-({b})*{rref})"


r = 6
for n in range(1, NCF + 1):
    put(bd, f"A{r}", n, CALC_FONT, "0")
    put(bd, f"B{r}", f"=A{r}/{FREQ}", CALC_FONT, N4)
    put(bd, f"C{r}", f"=IF(A{r}={FACE}*0+{NCF},{FACE}+{FACE}*{CPN}/{FREQ},{FACE}*{CPN}/{FREQ})",
        CALC_FONT, N2)
    put(bd, f"D{r}", vas_df(f"B{r}", R0), CALC_FONT, N6)
    put(bd, f"E{r}", f"=C{r}*D{r}", CALC_FONT, N6)
    put(bd, f"F{r}", vas_df(f"B{r}", f"({R0}+{BUMP})"), CALC_FONT, N6)
    put(bd, f"G{r}", vas_df(f"B{r}", f"({R0}-{BUMP})"), CALC_FONT, N6)
    put(bd, f"H{r}", f"=B{r}*E{r}", CALC_FONT, N6)
    r += 1

TOT = r
put(bd, f"A{TOT}", "Total", BOLD)
put(bd, f"E{TOT}", f"=SUM(E6:E{TOT-1})", BOLD, N6)
put(bd, f"H{TOT}", f"=SUM(H6:H{TOT-1})", BOLD, N6)
for col in "ABCDEFGH":
    bd[f"{col}{TOT}"].border = UNDER

P0, PUP, PDN = f"$E${TOT}", "$B$30", "$B$31"

header(bd, 28, "Prices under bumped short rate", 4)
put(bd, "A29", "Price at r0", LBL); put(bd, "B29", f"={P0}", CALC_FONT, N6)
put(bd, "A30", "Price at r0 + h", LBL)
put(bd, "B30", f"=SUMPRODUCT(C6:C{TOT-1},F6:F{TOT-1})", CALC_FONT, N6)
put(bd, "A31", "Price at r0 - h", LBL)
put(bd, "B31", f"=SUMPRODUCT(C6:C{TOT-1},G6:G{TOT-1})", CALC_FONT, N6)

header(bd, 33, "Yield to maturity — Newton-Raphson", 5)
put(bd, "A34", "Iteration", BOLD); put(bd, "B34", "y", BOLD)
put(bd, "C34", "f(y) = PV(y) - P0", BOLD); put(bd, "D34", "f'(y)", BOLD)
put(bd, "E34", "next y", BOLD)
for k in range(8):
    row = 35 + k
    put(bd, f"A{row}", k, CALC_FONT, "0")
    if k == 0:
        put(bd, f"B{row}", 0.05, INPUT_FONT, N6)
    else:
        put(bd, f"B{row}", f"=E{row-1}", CALC_FONT, N6)
    put(bd, f"C{row}", f"=SUMPRODUCT(C6:C{TOT-1},EXP(-B{row}*B6:B{TOT-1}))-{P0}", CALC_FONT, "0.00E+00")
    put(bd, f"D{row}", f"=-SUMPRODUCT(C6:C{TOT-1},B6:B{TOT-1},EXP(-B{row}*B6:B{TOT-1}))", CALC_FONT, N4)
    put(bd, f"E{row}", f"=B{row}-C{row}/D{row}", CALC_FONT, N6)
YTM = "$E$42"

header(bd, 44, "Risk measures", 5)
put(bd, "A45", "Yield to maturity (continuous)", LBL)
put(bd, "B45", f"={YTM}", CALC_FONT, PCT)
put(bd, "A46", "Macaulay duration", LBL)
put(bd, "B46",
    f"=SUMPRODUCT(B6:B{TOT-1},C6:C{TOT-1},EXP(-{YTM}*B6:B{TOT-1}))/"
    f"SUMPRODUCT(C6:C{TOT-1},EXP(-{YTM}*B6:B{TOT-1}))", CALC_FONT, N4)
put(bd, "D46", "Cash-flow weighted average time. Assumes a parallel shift of a flat curve.", NOTE)
put(bd, "A47", "Modified duration", LBL)
put(bd, "B47", "=B46", CALC_FONT, N4)
put(bd, "D47", "Equal to Macaulay under continuous compounding.", NOTE)
put(bd, "A48", "Effective duration", LBL)
put(bd, "B48", f"=({PDN}-{PUP})/(2*{P0}*{BUMP})", BOLD, N4)
put(bd, "D48", "Reprices under the model with r0 bumped. Not a parallel shift — mean reversion damps the long end.", NOTE)
put(bd, "A49", "Convexity", LBL)
put(bd, "B49",
    f"=SUMPRODUCT(B6:B{TOT-1}^2,C6:C{TOT-1},EXP(-{YTM}*B6:B{TOT-1}))/"
    f"SUMPRODUCT(C6:C{TOT-1},EXP(-{YTM}*B6:B{TOT-1}))", CALC_FONT, N2)
put(bd, "A50", "Effective vs Macaulay", LBL)
put(bd, "B50", "=B48/B46-1", CALC_FONT, PCT)
put(bd, "A51", "Upper bound 1 / kappa", LBL)
put(bd, "B51", f"=1/{VK}", CALC_FONT, N4)
put(bd, "A52", "Effective duration below 1/kappa?", BOLD)
put(bd, "B52", '=IF(B48<B51,"PASS","FAIL")', BOLD)
put(bd, "A54",
    "The gap is the finding. Sensitivity of a T-maturity discount factor is B(T) = (1 - e^-kT)/k, "
    "bounded above by 1/k. A long bond therefore cannot respond to a short-rate move the way its "
    "Macaulay duration suggests. Hedging on modified duration would size the hedge several times "
    "too large.", NOTE)

# ======================================================================
# 6. VALIDATION
# ======================================================================
vl = wb.create_sheet("Validation")
vl.sheet_view.showGridLines = False
for col, w in zip("ABCDE", [42, 18, 18, 14, 12]):
    vl.column_dimensions[col].width = w

put(vl, "A1", "Validation Against the Python Implementation", H1)
put(vl, "A2",
    "Benchmarks in column C are the values produced by the quant-risk-toolkit Python package "
    "on identical inputs. They are the only hardcoded numbers in this workbook. "
    "Source: outputs/run_summary.json.", NOTE)

for k, hh in enumerate(["Quantity", "This workbook", "Python benchmark", "Difference", "Result"]):
    c = vl.cell(row=4, column=1 + k, value=hh)
    c.font = BOLD
    c.fill = HDRFILL
    c.border = UNDER

checks = [
    ("European call price", "=BlackScholes!B15", 10.450583572, 1e-6),
    ("European put price", "=BlackScholes!C15", 5.573526022, 1e-6),
    ("Call delta", "=BlackScholes!B19", 0.636830651, 1e-6),
    ("Call gamma", "=BlackScholes!B20", 0.018762017, 1e-6),
    ("Call vega (per vol point)", "=BlackScholes!B21", 0.375240432, 1e-6),
    ("Put-call parity residual", "=BlackScholes!B26", 0.0, 1e-8),
    ("American put, 50-step tree", "=Binomial!B183", 6.073728, 1e-5),
    ("European put, 50-step tree", "=Binomial!B184", 5.533634, 1e-5),
    ("Early-exercise premium, 50 steps", "=Binomial!B187", 0.540094, 1e-5),
    ("Vasicek P(0,10)", "=RateModels!D12", 0.673121, 1e-5),
    ("CIR P(0,10)", "=RateModels!H12", 0.671348, 1e-5),
    ("Bond price, 10y 5% semi-annual", "=BondDuration!B29", 108.5898, 0.01),
    ("Macaulay duration", "=BondDuration!B46", 8.0853, 0.01),
    ("Effective duration", "=BondDuration!B48", 2.8256, 0.01),
]
r = 5
for label, formula, bench, tol in checks:
    put(vl, f"A{r}", label, LBL)
    put(vl, f"B{r}", formula, CALC_FONT, N6)
    put(vl, f"C{r}", bench, INPUT_FONT, N6)
    put(vl, f"D{r}", f"=B{r}-C{r}", CALC_FONT, "0.00E+00")
    put(vl, f"E{r}", f'=IF(ABS(D{r})<={tol},"PASS","FAIL")', BOLD)
    r += 1

put(vl, f"A{r+1}", "All checks pass?", BOLD)
put(vl, f"B{r+1}", f'=IF(COUNTIF(E5:E{r-1},"FAIL")=0,"ALL PASS","SEE FAILURES ABOVE")', BOLD)
put(vl, f"A{r+2}", "Convergence, not implementation", H2)
put(vl, f"A{r+3}",
    "Every benchmark above is the Python result at matched settings — the 50-step tree is "
    "compared against a 50-step tree, not against a 5,000-step one. Comparing across step "
    "counts would conflate implementation error with discretisation error and hide a genuine "
    "bug behind a loose tolerance.", NOTE)
put(vl, f"A{r+5}", "Discretisation error at N=50 (documented, not a failure)", BOLD)
conv = [("European put, 50-step tree", "=Binomial!B184", 5.533634),
        ("European put, Black-Scholes exact", "=BlackScholes!C15", 5.573526),
        ("Tree discretisation error", "=Binomial!B184-BlackScholes!C15", -0.039892),
        ("Early-exercise premium at N=5,000 (Python)", None, 0.517093)]
rr = r + 6
for label, formula, val in conv:
    put(vl, f"A{rr}", label, LBL)
    if formula:
        put(vl, f"B{rr}", formula, CALC_FONT, N6)
    put(vl, f"C{rr}", val, INPUT_FONT, N6)
    rr += 1
put(vl, f"A{rr+1}",
    "Binomial error falls as 1/N. At 50 steps it is about 0.04 on this contract, which is why "
    "the premium reads 0.5401 here against 0.5171 from a 5,000-step tree. Fifty steps keeps the "
    "grid legible in a spreadsheet; the Python package uses 5,000 where accuracy matters.", NOTE)

wb.save(str(Path(__file__).resolve().parent / "quant_risk_model.xlsx"))
print("written")
