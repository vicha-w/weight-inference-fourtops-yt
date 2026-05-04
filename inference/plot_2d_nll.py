import uproot
import numpy as np
import matplotlib.pyplot as plt
from scipy.interpolate import LinearNDInterpolator
import mplhep as hep
hep.style.use("CMS")

import argparse

parser = argparse.ArgumentParser()
parser.add_argument("filename")
parser.add_argument("lumi")
args = parser.parse_args()
lumi = args.lumi
inputfile = args.filename

# Adjust these numbers with actual cross section measurements per each luminosity value.

cross_section_68 = {49.81: 47.87545882566669,
 138: 37.601760512596634,
 500: 30.940398021415614,
 1000: 29.142227072393453,
 1500: 28.45443515789561,
 2000: 28.086296947348163,
 2500: 27.855826373471128,
 3000: 27.69764979825518}
cross_section_68_lower = {49.81: 0.0,
 138: 1.2491048456581395,
 500: 5.870074182719559,
 1000: 6.740792268976252,
 1500: 7.017553451528156,
 2000: 7.1534069331257815,
 2500: 7.23420831465167,
 3000: 7.287976736901805}
cross_section_95 = {49.81: 109.77953842707807,
 138: 80.14714477556207,
 500: 60.673432147926086,
 1000: 55.252318180464066,
 1500: 53.128597445268554,
 2000: 51.97665126536975,
 2500: 51.24841723165818,
 3000: 50.744706740781034}
cross_section_95_lower = {49.81: 0.0,
 138: 0.0,
 500: 0.29264027392367853,
 1000: 2.8296783198998656,
 1500: 3.3169279128119804,
 2000: 3.5113009540203874,
 2500: 3.6177881202170648,
 3000: 3.6854381527403848}

proper_label = {
    49.81: "2017 CMS",
    138: "2016–2018 CMS",
    3000: "HL-LHC"
}

twodim_scan_test_file = uproot.open(f"higgsCombine_yt_vs_yttth_scan_inclusive_{lumi}.MultiDimFit.mH120.root")
yt_list, yt_tth_list, deltaNLL_list = twodim_scan_test_file["limit"].arrays(["yt", "bt", "deltaNLL"], library="np", how=list)
deltaNLL_interpolator = LinearNDInterpolator(list(zip(yt_list, yt_tth_list)), deltaNLL_list)
yt_space  = np.linspace(0, 3.5, 71)
yt_tth_space = np.linspace(0, 3.5, 71)
yt_mesh, yt_tth_mesh = np.meshgrid(yt_space, yt_tth_space)
deltaNLL_mesh = 2*deltaNLL_interpolator(yt_mesh, yt_tth_mesh)

cross_section_mesh = 14.65 * (9.998 - 1.522*yt_mesh**2 + 2.883*yt_tth_mesh**2 + 1.173**yt_mesh**4 + 2.713*yt_mesh**2*yt_tth_mesh**2 + 1.827*yt_tth_mesh**4) / (9.998-1.522*yt_mesh**2+1.173*yt_mesh**4)


plt.figure(figsize=(12, 8))
cp = plt.contour(yt_mesh, yt_tth_mesh, deltaNLL_mesh, levels=[2.29574892889864, 2*np.log(20)], colors="black", linestyles=["--", "-"])
cp_from_xsect = plt.contour(yt_mesh, yt_tth_mesh, cross_section_mesh, levels=[cross_section_95_lower[float(lumi)], cross_section_68[float(lumi)], cross_section_95[float(lumi)]], colors="red", linestyles=["-", "--", "-"])
plt.clabel(cp, fmt={2.29574892889864:"68% CL", 2*np.log(20):"95% CL"}, colors="black", fontsize=15)
plt.clabel(cp_from_xsect, fmt={cross_section_68[float(lumi)]: "68% CL", cross_section_95[float(lumi)]: "95% CL"}, colors="red", fontsize=15)
plt.contourf(yt_mesh, yt_tth_mesh, deltaNLL_mesh, levels=np.linspace(0, np.log(10)*3, 401), cmap="Wistia_r", extend="max")
plt.xlabel("$a_t$")
plt.ylabel("$b_t$")
hep.cms.label(llabel="$t\\bar{t}H$ and $t\\bar{t}$ parametrised", exp="", rlabel=proper_label[float(lumi)] if float(lumi) in proper_label.keys() else f"{lumi} fb$^{{-1}}$")
cbar = plt.colorbar(label="2$\\Delta$NLL")
cbar.set_ticks(ticks=[0, 2.29574892889864, 2*np.log(20)], labels=[0, 2.3, 6.0])
sm_point = plt.plot([1], [0], label="SM", color="white", marker="*", markersize=20, markeredgecolor="black", linestyle="")
plt.legend(
    [
        cp.legend_elements()[0][1], cp_from_xsect.legend_elements()[0][0], sm_point[0]
    ]
    , ["direct inference", "inference via cross section", "$a_t = 1$, $b_t = 0$"]
    )

plt.savefig(f"yt_vs_bt_{lumi}.png", bbox_inches="tight")
plt.savefig(f"yt_vs_bt_{lumi}.pdf", bbox_inches="tight")
