import uproot
import ROOT as pyr
import numpy as np
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("template_file")
parser.add_argument("outdir")
args = parser.parse_args()

TEMPLATE_OUTDIR = args.outdir
LUMINOSITY = 49.81

template_file = uproot.open(args.template_file)

categories = ["ttH", "tttt", "ttbar"]

hist_variants = {
    "tttt": [
        "",
        "_jesUp", "_jesDown", "_jerUp", "_jerDown",
        "_isrUp", "_isrDown", "_fsrUp", "_fsrDown",
        "_muRnomFUp", "_muRnomFDown", "_muFNomRUp", "_muFNomRDown",
        "_muRFCorrUp", "_muRFCorrDown"
    ],
    "ttbar": [
        "",
        "_jesUp", "_jesDown", "_jerUp", "_jerDown",
        "_isrUp", "_isrDown", "_fsrUp", "_fsrDown",
        "_muRnomFUp", "_muRnomFDown", "_muFNomRUp", "_muFNomRDown",
        "_muRFCorrUp", "_muRFCorrDown"
    ],
    "ttH": [
        "",
        "_jesUp", "_jesDown", "_jerUp", "_jerDown",
        "_isrUp", "_isrDown", "_fsrUp", "_fsrDown",
        "_muRnomFUp", "_muRnomFDown", "_muFNomRUp", "_muFNomRDown",
        "_muRFCorrUp", "_muRFCorrDown"
    ]
}

yt_values = sorted(list(range(0, 601, 50)) + [172.5])
hist_categories = []
for key in template_file.keys():
    if key.split('_')[0] != "ttH": continue
    if len(key.split('_')) != 3: continue
    hist_category_name = '_'.join(key.split('_')[1:3]).split(';')[0]
    if hist_category_name not in hist_categories: 
        hist_categories.append(hist_category_name)
        print("Category added: " + hist_category_name)

ttbar_fitting_coeffs = {}
tttt_fitting_coeffs = {}
for namestring, target_dict, fitting_degree in [("ttbar", ttbar_fitting_coeffs, 2), ("tttt", tttt_fitting_coeffs, 4)]:
    for hist_category in hist_categories:
        ttbar_nominal = []
        for yt in yt_values:
            ttbar_nominal.append(template_file[f"{namestring}_{yt if yt != 172.5 else 'SM'}_{hist_category}"].values())
        ttbar_nominal = np.array(ttbar_nominal)
        for i, coeff_set in enumerate([np.polyfit(np.array(yt_values)/172.5, bincontent, fitting_degree) for bincontent in ttbar_nominal.transpose()]):
            target_dict[f"{hist_category}_bin_{i+1}"] = coeff_set

bin_names = tttt_fitting_coeffs.keys()
yields_dict = {}
for bin in bin_names:
    yields_dict[bin] = {}
    yields_dict[bin]["ttbar"] = template_file["ttbar_SM_" + '_'.join(bin.split('_')[0:2])].values()[int(bin.split('_')[-1])-1]
    yields_dict[bin]["tttt"]  = template_file["tttt_SM_"  + '_'.join(bin.split('_')[0:2])].values()[int(bin.split('_')[-1])-1]
    yields_dict[bin]["ttH"]   = template_file["ttH_"      + '_'.join(bin.split('_')[0:2])].values()[int(bin.split('_')[-1])-1]

bin_name_tuple = []
for bin in bin_names:
    bin_name_tuple.append((bin, int(bin.split('_')[-1])-1, "cut_"+bin))

process_names = ["ttbar", "ttH", "tttt"]
unc_names = ["jes", "jer", "isr", "fsr", "muRnomF", "muFnomR", "muRFcorr"]
for (binname, binnum, save_binname) in bin_name_tuple:
    catname = '_'.join(binname.split('_')[0:2])
    gethist_list = []
    for process in process_names:
        gethist_list.append((f"{process}_{binname}", f"{process + "_SM" if process in ["tttt", "ttbar"] else process}_{catname}"))
        for unc in unc_names:
            process_proper = process + "_SM" if process in ["tttt", "ttbar"] else process
            if unc in ["isr", "fsr", "muRnomF", "muFnomR", "muRFcorr"]:
                if unc == "fsr":
                    gethist_list.append((f"{process}_{binname}_{process}_{unc}Up",   f"{process_proper}_{catname}_{unc}Up"))
                    gethist_list.append((f"{process}_{binname}_{process}_{unc}Down", f"{process_proper}_{catname}_{unc}Down"))
                else:
                    gethist_list.append((f"{process}_{binname}_{process}_{unc}Up", f"{process_proper}_{catname}_{unc}Up"))
                    gethist_list.append((f"{process}_{binname}_{process}_{unc}Down", f"{process_proper}_{catname}_{unc}Down"))
            else:
                gethist_list.append((f"{process}_{binname}_{unc}Up", f"{process_proper}_{catname}_{unc}Up"))
                gethist_list.append((f"{process}_{binname}_{unc}Down", f"{process_proper}_{catname}_{unc}Down"))
    gethist_list.append((f"data_obs_{binname}", f"data_obs_{catname}"))
    
    outfile = uproot.recreate(TEMPLATE_OUTDIR + f"/inclusive_{LUMINOSITY}_{binname}.root")
    for outhistname, histname in gethist_list:
        hist_out = pyr.TH1D(outhistname, outhistname, 1, 0, 1)
        hist_out.SetBinContent(1, template_file[histname].values()[binnum])
        hist_out.SetBinError(1, template_file[histname].errors()[binnum])
        outfile[outhistname] = hist_out
    outfile.close()

for (binname, binnum, save_binname) in bin_name_tuple:
    catname = '_'.join(binname.split('_')[0:2])
    combine_card_header = f"# yt fit for {binname}"
    combine_card_channels = """
imax 1
jmax 2
kmax *
    """
    combine_card_shapedef = ""
    for process in ["ttbar", "ttH", "tttt", "data_obs"]:
        if process != "data_obs": 
            combine_card_shapedef += f"shapes {process} * inclusive_{LUMINOSITY}_{binname}.root {process}_{binname} {process}_{binname}_$SYSTEMATIC\n"
        else: combine_card_shapedef += f"shapes {process} * inclusive_{LUMINOSITY}_{binname}.root {process}_{binname}\n"
    
    
    combine_card_fakeobs_bin = f"bin        \t{save_binname}"
    combine_card_fakeobs_obs = f"observation\t-1"

    combine_card_rate_bin          = "bin    \t"
    combine_card_rate_process_name = "process\t"
    combine_card_rate_process_num  = "process\t"
    combine_card_rate_process_rate = "rate\t"
    
    combine_card_rate_bin += (save_binname + '\t')*3
    for process, procnum in zip(["ttbar", "ttH", "tttt"], [1, 2, 0]):
        rate = template_file[(process + "_SM" if process in ["tttt", "ttbar"] else process) + '_' + catname].values()[binnum]
        combine_card_rate_process_name += process + '\t'
        combine_card_rate_process_num  += str(procnum) + '\t'
        combine_card_rate_process_rate += f"{rate:.3e}" + '\t'
    
    combine_card_unc = ""
    
    combine_card_unclist = [
        ("lumi", "lnN", {"ttbar": 1.02, "ttH": 1.02, "tttt": 1.02}),
        ("jes", "shape", ["ttbar", "ttH", "tttt"]),
        ("jer", "shape", ["ttbar", "ttH", "tttt"]),
        ("ttbar_muRnomF", "shape",  ["ttbar"]),
        ("ttbar_muFnomR", "shape",  ["ttbar"]),
        ("ttbar_muRFcorr", "shape", ["ttbar"]),
        ("ttbar_isr", "shape",  ["ttbar"]),
        ("ttbar_fsr", "shape",  ["ttbar"]),
        ("ttH_muRnomF", "shape",  ["ttH"]),
        ("ttH_muFnomR", "shape",  ["ttH"]),
        ("ttH_muRFcorr", "shape", ["ttH"]),
        ("ttH_isr", "shape",  ["ttH"]),
        ("ttH_fsr", "shape",  ["ttH"]),
        ("tttt_isr", "shape", ["tttt"]),
        ("tttt_fsr", "shape", ["tttt"]),
        ("tttt_muRnomF", "shape",  ["tttt"]),
        ("tttt_muFnomR", "shape",  ["tttt"]),
        ("tttt_muRFcorr", "shape", ["tttt"]),
        ("ttbb_norm", "lnN", {"ttbar": 1.08}),
        ("ttbar_xsect", "lnN", {"ttbar": 1.055}),
        ("ttH_norm", "lnN", {"ttH": 1.20}),
        ("tttt_norm", "lnN", {"tttt": 1.187}),
    ]

    # experimental group = jes jer
    # int_lumi group = lumi
    # theory_shapes group = ttbar_muRnomF ttbar_muFnomR ttbar_muRFcorr ttbar_isr ttbar_fsr ttH_muRnomF ttH_muFnomR ttH_muRFcorr ttH_isr ttH_fsr tttt_muRnomF tttt_muFnomR tttt_muRFcorr tttt_isr tttt_fsr
    # bkg_xsect group = ttbar_xsect ttH_norm
    # sig_xsect group = tttt_norm
    
    for uncname, unctype, vallist in combine_card_unclist:
        combine_card_unc += uncname + '\t' + unctype + '\t'
        for process in process_names:
            if unctype == "lnN":
                if process in vallist.keys(): combine_card_unc += f"{vallist[process]}\t"
                else: combine_card_unc += "-\t"
            elif unctype == "shape": combine_card_unc += f"{1 if process in vallist else '-'}\t"
        combine_card_unc += '\n'
    
    combine_card_customparams = "yt\tparam\t1.\t1.\t[0,3.5]\n"

    tttt_polynomial_print = lambda c: f"{c[0]:.3e}*@0^4{c[1]:+.3e}*@0^3{c[2]:+.3e}*@0^2{c[3]:+.3e}*@0{c[4]:+.3e}"
    ttbar_polynomial_print = lambda c: f"{c[0]:.3e}*@0^2{c[1]:+.3e}*@0{c[2]:+.3e}"
    tttt_fitting  = tttt_polynomial_print(tttt_fitting_coeffs[binname])
    ttbar_fitting = ttbar_polynomial_print(ttbar_fitting_coeffs[binname])

    tttt_nominal_count  = template_file["tttt_SM_" + catname].values()[binnum]
    ttbar_nominal_count = template_file["ttbar_SM_" + catname].values()[binnum]

    combine_card_customparams += f"{save_binname}_ttttrate       rateParam       {save_binname}  tttt  ({tttt_fitting})/{tttt_nominal_count:.3e} yt\n"
    combine_card_customparams += f"{save_binname}_ttbarrate      rateParam       {save_binname}  ttbar ({ttbar_fitting})/{ttbar_nominal_count:.3e} yt\n"

    combine_card_lists = [
        combine_card_header,
        "---",
        combine_card_channels,
        "---",
        combine_card_shapedef,
        "---",
        combine_card_fakeobs_bin,
        combine_card_fakeobs_obs,
        "---",
        combine_card_rate_bin,
        combine_card_rate_process_name,
        combine_card_rate_process_num,
        combine_card_rate_process_rate,
        combine_card_unc,
        combine_card_customparams
    ]

    with open(TEMPLATE_OUTDIR + f"/datacard_{LUMINOSITY}_{binname}.txt", 'w') as datacard_file:
        for line in combine_card_lists: datacard_file.write(line + '\n')