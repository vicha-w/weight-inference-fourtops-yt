import uproot
import ROOT as pyr
import array
import numpy as np
import pandas as pd
import glob
import os
import matplotlib.pyplot as plt
import statsmodels.api as sm
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("inputdir")
parser.add_argument("outputdir")
args = parser.parse_args()

HISTBINS = [0, 0.38, 0.46, 0.51, 0.54, 0.59, 1]

TEMPLATE_DIR = args.outputdir 

fourtops_files = {
    unc: glob.glob(f"{args.inputdir}/fourtops/*_{unc}.csv") for unc in ["nominal", "jesTotalUp", "jesTotalDown", "jerUp", "jerDown"]
}

ttbar_files = {
    unc: glob.glob(f"{args.inputdir}/ttbar/*_{unc}.csv") for unc in ["nominal", "jesTotalUp", "jesTotalDown", "jerUp", "jerDown"]
}

ttH_files = {
    unc: glob.glob(f"{args.inputdir}/ttH/*_{unc}.csv") for unc in ["nominal", "jesTotalUp", "jesTotalDown", "jerUp", "jerDown"]
}

fourtops_df = {}
ttbar_df = {}
ttH_df = {}
for key in ["nominal", "jesTotalUp", "jesTotalDown", "jerUp", "jerDown"]:
    fourtops_df[key] = pd.concat([pd.read_csv(f, comment="#") for f in fourtops_files[key]])
    ttbar_df[key]    = pd.concat([pd.read_csv(f, comment="#") for f in ttbar_files[key]])
    ttH_df[key]      = pd.concat([pd.read_csv(f, comment="#") for f in ttH_files[key]])

luminosity = 49.81 # 2017 lumi
# Change these numbers with the number of raw events generated in inference samples!
fourtops_rawcount = 7537996
ttbar_rawcount = 10214585
ttH_rawcount = 7825000


fourtops_sm_xsect_fb = 14.65 # arXiv:2212.03259v2

fourtops_lumiscale = luminosity*fourtops_sm_xsect_fb/fourtops_rawcount
ttbar_lumiscale = luminosity*1456/ttbar_rawcount
ttH_lumiscale = luminosity*295/ttH_rawcount

def generate_series(input_df, output_column="ytmodel_output", tttt_cut=0.5, tth_cut=0.5, tttt_cut_step = 0.1, tth_cut_step = 0.1):
    cut = (input_df["classification_output"] >= tttt_cut) & (input_df["classification_output"] < tttt_cut + tttt_cut_step) \
          & (input_df["classification_output_ttH"] >= tth_cut) & ((input_df["classification_output_ttH"] < tth_cut + tth_cut_step))
    ttbar_series = input_df[cut][output_column].to_numpy()
    return ttbar_series

def create_lowess(nominal: tuple, upper: tuple, lower: tuple, symmetrize=True, limit=0.5):
    x_edges = nominal[1]
    x_points = (x_edges[:-1] + x_edges[1:])/2
    nominal_y = nominal[0]
    upper_y = upper[0]
    lower_y = lower[0]

    upper_y_nonzero = []
    lower_y_nonzero = []

    for i, index in enumerate(np.flatnonzero(nominal_y)):
        upper_y_nonzero.append(1+(upper_y[index]-lower_y[index])/nominal_y[index] if symmetrize else upper_y[index]/nominal_y[index])
        lower_y_nonzero.append(1-(upper_y[index]-lower_y[index])/nominal_y[index] if symmetrize else lower_y[index]/nominal_y[index])

    lowess = sm.nonparametric.lowess
    upper_after_lowess = lowess(upper_y_nonzero, x_points[np.flatnonzero(nominal_y)], frac=1)[:, 1]
    lower_after_lowess = lowess(lower_y_nonzero, x_points[np.flatnonzero(nominal_y)], frac=1)[:, 1]
    
    for i, index in enumerate(np.flatnonzero(nominal_y)):
        final_upper = np.sign(upper_after_lowess[i]-1)*limit+1 if np.abs(upper_after_lowess[i]-1) > limit else upper_after_lowess[i]
        final_lower = np.sign(lower_after_lowess[i]-1)*limit+1 if np.abs(lower_after_lowess[i]-1) > limit else lower_after_lowess[i]
        upper[0][index] = final_upper*nominal_y[index]
        lower[0][index] = final_lower*nominal_y[index]

def create_lowess_pyr(nominal, upper, lower, symmetrize=True, limit=0.5):
    x_edges = [nominal.GetBinLowEdge(i) for i in range(1, nominal.GetNbinsX()+2)]
    x_points = [(x_edges[i]+x_edges[i+1])/2 for i in range(len(x_edges)-1)]
    
    nominal_y = np.array([nominal.GetBinContent(i) for i in range(1, nominal.GetNbinsX()+1)])
    upper_y   = np.array([upper.GetBinContent(i) for i in range(1, upper.GetNbinsX()+1)])
    lower_y   = np.array([lower.GetBinContent(i) for i in range(1, lower.GetNbinsX()+1)])

    graph_upper = pyr.TGraphErrors()
    graph_lower = pyr.TGraphErrors()
    for i, index in enumerate(np.flatnonzero(nominal_y)):
        graph_upper.SetPoint(i, x_points[index], 1+(upper_y[index]-lower_y[index])/nominal_y[index] if symmetrize else upper_y[index]/nominal_y[index])
        graph_lower.SetPoint(i, x_points[index], 1-(upper_y[index]-lower_y[index])/nominal_y[index] if symmetrize else lower_y[index]/nominal_y[index])
    
    if graph_upper.GetN() == 0: return

    graph_upper_smooth = pyr.TGraphSmooth()
    graph_lower_smooth = pyr.TGraphSmooth()

    graph_upper_out = graph_upper_smooth.SmoothLowess(graph_upper, "", 1.0)
    graph_lower_out = graph_lower_smooth.SmoothLowess(graph_lower, "", 1.0)

    for i, index in enumerate(np.flatnonzero(nominal_y)):
        final_upper = np.sign(graph_upper_out.GetPointY(i)-1)*limit+1 if np.abs(graph_upper_out.GetPointY(i)-1) > limit else graph_upper_out.GetPointY(i)
        final_lower = np.sign(graph_lower_out.GetPointY(i)-1)*limit+1 if np.abs(graph_lower_out.GetPointY(i)-1) > limit else graph_lower_out.GetPointY(i)
        upper.SetBinContent(int(index)+1, final_upper*nominal_y[index])
        lower.SetBinContent(int(index)+1, final_lower*nominal_y[index])

def make_histograms_pyr(histname, input_series, bins, weights=None, constant_scale:float=1):
    mountainrange = np.histogram(input_series, bins, weights=weights)
    histcache = pyr.TH1D(histname, histname, len(bins)-1, array.array('f', bins))
    for i in range(1, len(bins)): histcache.SetBinContent(i, mountainrange[0][i-1])
    histcache.Sumw2()
    histcache.Scale(constant_scale)
    return histcache

os.makedirs(TEMPLATE_DIR, exist_ok=True)
os.makedirs(TEMPLATE_DIR + "/mountainrange_plot", exist_ok=True)
os.makedirs(TEMPLATE_DIR + "/mountainrange_normalised", exist_ok=True)
os.makedirs(TEMPLATE_DIR + "/ttbar_mountainrange_normalised", exist_ok=True)
os.makedirs(TEMPLATE_DIR + "/ttbar_mountainrange_difference", exist_ok=True)

muRF_variations = ['MEweight_murDown_mufDown',
    'MEweight_murDown_mufNominal', 'MEweight_murDown_mufUp',
    'MEweight_murNominal_mufDown', 'MEweight_murNominal_mufNominal',
    'MEweight_murNominal_mufUp', 'MEweight_murUp_mufDown',
    'MEweight_murUp_mufNominal', 'MEweight_murUp_mufUp']

muRF_variations_dict = {
    "muRnomFUp": "MEweight_murUp_mufNominal",
    "muRnomFDown": "MEweight_murDown_mufNominal",
    "muFnomRUp": "MEweight_murNominal_mufUp",
    "muFnomRDown": "MEweight_murNominal_mufDown",
    "muRFcorrUp": "MEweight_murUp_mufUp",
    "muRFcorrDown": "MEweight_murDown_mufDown"
}

outfile = uproot.recreate(TEMPLATE_DIR + f"/inclusive_{luminosity}.root")

figure_hist_collection = plt.figure(figsize=(20, 20), facecolor="white")
figure_hist_array = figure_hist_collection.subplots(10, 10)
for tttt_cut_proto in range(0, 10):
    for tth_cut_proto in range(0, 10): figure_hist_array[tttt_cut_proto, tth_cut_proto].axis("off")

#for tttt_cut in np.linspace(0.0, 0.9, 10):
for tttt_cut_proto in range(0, 10):
    tttt_cut = tttt_cut_proto/10
    #for tth_cut in np.linspace(0.0, 1-tttt_cut, int((1-tttt_cut)/0.1)):
    for tth_cut_proto in range(0, 10-tttt_cut_proto):
        tth_cut = tth_cut_proto/10

        ttbar_series    = generate_series(ttbar_df["nominal"],    tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttH_series      = generate_series(ttH_df["nominal"],      tttt_cut=tttt_cut, tth_cut=tth_cut)
        fourtops_series = generate_series(fourtops_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut)

        print(f"Distribution from cut with tttt = {tttt_cut} and ttH = {tth_cut} has the following events")
        print(f"ttbar: {ttbar_series.shape}")
        print(f"ttH: {ttH_series.shape}")
        print(f"tttt: {fourtops_series.shape}")

        ttbar_weight_series = {}
        fourtops_weight_series = {}
        for yt in list(range(0, 601, 50)) + ["SM"]:
            ttbar_weight_series[yt]    = generate_series(ttbar_df["nominal"],    output_column=f"weights_yt_{'sm' if yt == 'SM' else yt}", tttt_cut=tttt_cut, tth_cut=tth_cut)
            fourtops_weight_series[yt] = generate_series(fourtops_df["nominal"], output_column=f"weights_yt_{'sm' if yt == 'SM' else yt}", tttt_cut=tttt_cut, tth_cut=tth_cut)

        ttbar_ISRup_series   = generate_series(ttbar_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRUp_FSRNominal")
        ttbar_ISRdown_series = generate_series(ttbar_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRDown_FSRNominal")
        ttbar_FSRup_series   = generate_series(ttbar_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRNominal_FSRUp")
        ttbar_FSRdown_series = generate_series(ttbar_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRNominal_FSRDown")

        ttH_ISRup_series   = generate_series(ttH_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRUp_FSRNominal")
        ttH_ISRdown_series = generate_series(ttH_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRDown_FSRNominal")
        ttH_FSRup_series   = generate_series(ttH_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRNominal_FSRUp")
        ttH_FSRdown_series = generate_series(ttH_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRNominal_FSRDown")

        fourtops_ISRup_series   = generate_series(fourtops_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRUp_FSRNominal")
        fourtops_ISRdown_series = generate_series(fourtops_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRDown_FSRNominal")
        fourtops_FSRup_series   = generate_series(fourtops_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRNominal_FSRUp")
        fourtops_FSRdown_series = generate_series(fourtops_df["nominal"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column="PSweight_ISRNominal_FSRDown")

        ttbar_jesup_series   = generate_series(ttbar_df["jesTotalUp"],   tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttbar_jesdown_series = generate_series(ttbar_df["jesTotalDown"], tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttbar_jerup_series   = generate_series(ttbar_df["jerUp"],        tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttbar_jerdown_series = generate_series(ttbar_df["jerDown"],      tttt_cut=tttt_cut, tth_cut=tth_cut)

        ttbar_weight_jesup_series   = {}
        ttbar_weight_jesdown_series = {}
        ttbar_weight_jerup_series   = {}
        ttbar_weight_jerdown_series = {}
        for yt in list(range(0, 601, 50)) + ["SM"]:
            ttbar_weight_jesup_series[yt]   = generate_series(ttbar_df["jesTotalUp"],   tttt_cut=tttt_cut, tth_cut=tth_cut, output_column=f"weights_yt_{'sm' if yt=='SM' else yt}")
            ttbar_weight_jesdown_series[yt] = generate_series(ttbar_df["jesTotalDown"], tttt_cut=tttt_cut, tth_cut=tth_cut, output_column=f"weights_yt_{'sm' if yt=='SM' else yt}")
            ttbar_weight_jerup_series[yt]   = generate_series(ttbar_df["jerUp"],        tttt_cut=tttt_cut, tth_cut=tth_cut, output_column=f"weights_yt_{'sm' if yt=='SM' else yt}")
            ttbar_weight_jerdown_series[yt] = generate_series(ttbar_df["jerDown"],      tttt_cut=tttt_cut, tth_cut=tth_cut, output_column=f"weights_yt_{'sm' if yt=='SM' else yt}")

        ttH_jesup_series   = generate_series(ttH_df["jesTotalUp"],   tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttH_jesdown_series = generate_series(ttH_df["jesTotalDown"], tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttH_jerup_series   = generate_series(ttH_df["jerUp"],        tttt_cut=tttt_cut, tth_cut=tth_cut)
        ttH_jerdown_series = generate_series(ttH_df["jerDown"],      tttt_cut=tttt_cut, tth_cut=tth_cut)

        fourtops_jesup_series   = generate_series(fourtops_df["jesTotalUp"], tttt_cut=tttt_cut, tth_cut=tth_cut)
        fourtops_jesdown_series = generate_series(fourtops_df["jesTotalDown"], tttt_cut=tttt_cut, tth_cut=tth_cut)
        fourtops_jerup_series   = generate_series(fourtops_df["jerUp"], tttt_cut=tttt_cut, tth_cut=tth_cut)
        fourtops_jerdown_series = generate_series(fourtops_df["jerDown"], tttt_cut=tttt_cut, tth_cut=tth_cut)

        fourtops_weight_jesup_series   = {}
        fourtops_weight_jesdown_series = {}
        fourtops_weight_jerup_series   = {}
        fourtops_weight_jerdown_series = {}
        for yt in list(range(0, 601, 50)) + ["SM"]:
            fourtops_weight_jesup_series[yt]   = generate_series(fourtops_df["jesTotalUp"],   tttt_cut=tttt_cut, tth_cut=tth_cut, 
                                                                 output_column=f"weights_yt_{'sm' if yt == 'SM' else yt}")
            fourtops_weight_jesdown_series[yt] = generate_series(fourtops_df["jesTotalDown"], tttt_cut=tttt_cut, tth_cut=tth_cut, 
                                                                 output_column=f"weights_yt_{'sm' if yt == 'SM' else yt}")
            fourtops_weight_jerup_series[yt]   = generate_series(fourtops_df["jerUp"],        tttt_cut=tttt_cut, tth_cut=tth_cut, 
                                                                 output_column=f"weights_yt_{'sm' if yt == 'SM' else yt}")
            fourtops_weight_jerdown_series[yt] = generate_series(fourtops_df["jerDown"],      tttt_cut=tttt_cut, tth_cut=tth_cut, 
                                                                 output_column=f"weights_yt_{'sm' if yt == 'SM' else yt}")

        ttbar_muRFvariations_series = {}
        ttH_muRFvariations_series = {}
        fourtops_muRFvariations_series = {}
        for propername in muRF_variations_dict.keys():
            key = muRF_variations_dict[propername]
            generate_muRF_series = lambda df, k: generate_series(df, output_column=k, tttt_cut=tttt_cut, tth_cut=tth_cut) \
                                                 / generate_series(df, output_column="MEweight_murNominal_mufNominal", tttt_cut=tttt_cut, tth_cut=tth_cut)
            ttbar_muRFvariations_series[propername]    = generate_muRF_series(ttbar_df["nominal"], key)
            ttH_muRFvariations_series[propername]      = generate_muRF_series(ttH_df["nominal"], key)
            fourtops_muRFvariations_series[propername] = generate_muRF_series(fourtops_df["nominal"], key)

        ttbar_mountainrange = {}
        fourtops_mountainrange = {}
        fourtops_staterr_mountainrange = {}
        
        ttbar_jesup_mountainrange   = {}
        ttbar_jesdown_mountainrange = {}
        ttbar_jerup_mountainrange   = {}
        ttbar_jerdown_mountainrange = {}

        fourtops_jesup_mountainrange   = {}
        fourtops_jesdown_mountainrange = {}
        fourtops_jerup_mountainrange   = {}
        fourtops_jerdown_mountainrange = {}

        for yt in list(range(0, 601, 50)) + ["SM"]:
            ttbar_jesup_mountainrange[yt] = {}
            ttbar_jesdown_mountainrange[yt] = {}
            ttbar_jerup_mountainrange[yt] = {}
            ttbar_jerdown_mountainrange[yt] = {}
            fourtops_jesup_mountainrange[yt] = {}
            fourtops_jesdown_mountainrange[yt] = {}
            fourtops_jerup_mountainrange[yt] = {}
            fourtops_jerdown_mountainrange[yt] = {}

        fourtops_mountainrange_test = np.histogram(fourtops_series, HISTBINS, weights=fourtops_weight_series[yt]*fourtops_lumiscale)
        ttbar_mountainrange_test    = np.histogram(ttbar_series, HISTBINS, weights=ttbar_weight_series[yt]*ttbar_lumiscale)
        ttH_mountainrange_test      = np.histogram(ttH_series, HISTBINS, weights=np.full(ttH_series.shape, ttH_lumiscale))

        total_yields = ttbar_mountainrange_test[0] + ttH_mountainrange_test[0]
        keep_index_bins = np.array([i for i in range(len(total_yields)) if (total_yields[i] != 0) and (fourtops_mountainrange_test[0][i] != 0)])
        keep_index_edges = [0] + [i+1 for i in range(len(total_yields)) if (total_yields[i] != 0) and (fourtops_mountainrange_test[0][i] != 0)]
        if len(keep_index_bins) == 0:
            print(f"Cut tttt = {tttt_cut} and ttH = {tth_cut} has no yields. Skipping...")
            figure_hist_array[tttt_cut_proto, tth_cut_proto].set_title(f"{tttt_cut:.2f}, {tth_cut:.2f}")
            continue

        binset = [HISTBINS[i] for i in keep_index_edges]
        fourtops_mountainrange["SM"] = make_histograms_pyr(f"tttt_SM_{tttt_cut:.2f}_{tth_cut:.2f}",  fourtops_series, binset, 
                                                           weights=fourtops_weight_series["SM"], constant_scale=fourtops_lumiscale)
        ttbar_mountainrange["SM"]    = make_histograms_pyr(f"ttbar_SM_{tttt_cut:.2f}_{tth_cut:.2f}", ttbar_series, binset, 
                                                           weights=ttbar_weight_series["SM"], constant_scale=ttbar_lumiscale)
        ttH_mountainrange            = make_histograms_pyr(f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}",   ttH_series, binset, constant_scale=ttH_lumiscale)
        
        ttH_jesup_mountainrange   = make_histograms_pyr(f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jesUp", ttH_jesup_series, binset, 
                                                        constant_scale=ttH_lumiscale)
        ttH_jesdown_mountainrange = make_histograms_pyr(f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jesDown", ttH_jesdown_series, binset, 
                                                        constant_scale=ttH_lumiscale)
        ttH_jerup_mountainrange   = make_histograms_pyr(f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jerUp", ttH_jerup_series, binset, 
                                                        constant_scale=ttH_lumiscale)
        ttH_jerdown_mountainrange = make_histograms_pyr(f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jerDown", ttH_jerdown_series, binset, 
                                                        constant_scale=ttH_lumiscale)
        create_lowess_pyr(ttH_mountainrange, ttH_jesup_mountainrange, ttH_jesdown_mountainrange)
        create_lowess_pyr(ttH_mountainrange, ttH_jerup_mountainrange, ttH_jerdown_mountainrange)

        for yt in list(range(0, 601, 50)) + ["SM"]:
            if yt != "SM": fourtops_mountainrange[yt] = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}", fourtops_series, binset,
                                                                            weights=fourtops_weight_series[yt], constant_scale=fourtops_lumiscale)
            fourtops_jesup_mountainrange[yt]   = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesUp", fourtops_jesup_series, binset, 
                                                                     weights=fourtops_weight_jesup_series[yt], constant_scale=fourtops_lumiscale)
            fourtops_jesdown_mountainrange[yt] = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesDown", fourtops_jesdown_series, binset, 
                                                                     weights=fourtops_weight_jesdown_series[yt], constant_scale=fourtops_lumiscale)
            fourtops_jerup_mountainrange[yt]   = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerUp", fourtops_jerup_series, binset, 
                                                                     weights=fourtops_weight_jerup_series[yt], constant_scale=fourtops_lumiscale)
            fourtops_jerdown_mountainrange[yt] = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerDown", fourtops_jerdown_series, binset, 
                                                                     weights=fourtops_weight_jerdown_series[yt], constant_scale=fourtops_lumiscale)

            if yt != "SM": ttbar_mountainrange[yt] = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}", ttbar_series, binset, 
                                                                         weights=ttbar_weight_series[yt], constant_scale=ttbar_lumiscale)
            ttbar_jesup_mountainrange[yt]   = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesUp", ttbar_jesup_series, binset, 
                                                                  weights=ttbar_weight_jesup_series[yt], constant_scale=ttbar_lumiscale)
            ttbar_jesdown_mountainrange[yt] = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesDown", ttbar_jesdown_series, binset, 
                                                                  weights=ttbar_weight_jesdown_series[yt], constant_scale=ttbar_lumiscale)
            ttbar_jerup_mountainrange[yt]   = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerUp", ttbar_jerup_series, binset, 
                                                                  weights=ttbar_weight_jerup_series[yt], constant_scale=ttbar_lumiscale)
            ttbar_jerdown_mountainrange[yt] = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerDown", ttbar_jerdown_series, binset, 
                                                                  weights=ttbar_weight_jerdown_series[yt], constant_scale=ttbar_lumiscale)

            create_lowess_pyr(fourtops_mountainrange[yt], fourtops_jesup_mountainrange[yt], fourtops_jesdown_mountainrange[yt])
            create_lowess_pyr(fourtops_mountainrange[yt], fourtops_jerup_mountainrange[yt], fourtops_jerdown_mountainrange[yt])
            create_lowess_pyr(ttbar_mountainrange[yt], ttbar_jesup_mountainrange[yt], ttbar_jesdown_mountainrange[yt])
            create_lowess_pyr(ttbar_mountainrange[yt], ttbar_jerup_mountainrange[yt], ttbar_jerdown_mountainrange[yt])
        
        ttH_ISRup_mountainrange   = make_histograms_pyr(f"ttH_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrUp", ttH_series, binset, 
                                                        weights=ttH_ISRup_series, constant_scale=ttH_lumiscale)
        ttH_ISRdown_mountainrange = make_histograms_pyr(f"ttH_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrDown", ttH_series, binset, 
                                                        weights=ttH_ISRdown_series, constant_scale=ttH_lumiscale)
        ttH_FSRup_mountainrange   = make_histograms_pyr(f"ttH_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrUp", ttH_series, binset, 
                                                        weights=ttH_FSRup_series, constant_scale=ttH_lumiscale)
        ttH_FSRdown_mountainrange = make_histograms_pyr(f"ttH_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrDown", ttH_series, binset, 
                                                        weights=ttH_FSRdown_series, constant_scale=ttH_lumiscale)

        fourtops_ISRup_mountainrange   = {}
        fourtops_ISRdown_mountainrange = {}
        fourtops_FSRup_mountainrange   = {}
        fourtops_FSRdown_mountainrange = {}
        ttbar_ISRup_mountainrange   = {}
        ttbar_ISRdown_mountainrange = {}
        ttbar_FSRup_mountainrange   = {}
        ttbar_FSRdown_mountainrange = {}

        for yt in list(range(0, 601, 50)) + ["SM"]:
            fourtops_ISRup_weight   = fourtops_weight_series[yt]*fourtops_ISRup_series
            fourtops_ISRdown_weight = fourtops_weight_series[yt]*fourtops_ISRdown_series
            fourtops_FSRup_weight   = fourtops_weight_series[yt]*fourtops_FSRup_series
            fourtops_FSRdown_weight = fourtops_weight_series[yt]*fourtops_FSRdown_series
            fourtops_ISRup_mountainrange[yt]   = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrUp", fourtops_series, binset, 
                                                                     weights=fourtops_ISRup_weight, constant_scale=fourtops_lumiscale)
            fourtops_ISRdown_mountainrange[yt] = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrDown", fourtops_series, binset, 
                                                                     weights=fourtops_ISRdown_weight, constant_scale=fourtops_lumiscale)
            fourtops_FSRup_mountainrange[yt]   = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrUp", fourtops_series, binset, 
                                                                     weights=fourtops_FSRup_weight, constant_scale=fourtops_lumiscale)
            fourtops_FSRdown_mountainrange[yt] = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrDown", fourtops_series, binset, 
                                                                     weights=fourtops_FSRdown_weight, constant_scale=fourtops_lumiscale)

            ttbar_ISRup_weight   = ttbar_weight_series[yt]*ttbar_ISRup_series
            ttbar_ISRdown_weight = ttbar_weight_series[yt]*ttbar_ISRdown_series
            ttbar_FSRup_weight   = ttbar_weight_series[yt]*ttbar_FSRup_series
            ttbar_FSRdown_weight = ttbar_weight_series[yt]*ttbar_FSRdown_series
            ttbar_ISRup_mountainrange[yt]   = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrUp", ttbar_series, binset, 
                                                                  weights=ttbar_ISRup_weight, constant_scale=ttbar_lumiscale)
            ttbar_ISRdown_mountainrange[yt] = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrDown", ttbar_series, binset, 
                                                                  weights=ttbar_ISRdown_weight, constant_scale=ttbar_lumiscale)
            ttbar_FSRup_mountainrange[yt]   = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrUp", ttbar_series, binset, 
                                                                  weights=ttbar_FSRup_weight, constant_scale=ttbar_lumiscale)
            ttbar_FSRdown_mountainrange[yt] = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrDown", ttbar_series, binset, 
                                                                  weights=ttbar_FSRdown_weight, constant_scale=ttbar_lumiscale)
        
        ttbar_muRF_mountainrange = {}
        ttH_muRF_mountainrange = {}
        fourtops_muRF_mountainrange = {}
        for propername in muRF_variations_dict.keys():
            ttbar_muRF_mountainrange[propername] = {}
            ttH_muRF_mountainrange[propername] = {}
            fourtops_muRF_mountainrange[propername] = {}

            ttH_muRF_mountainrange[propername] = make_histograms_pyr(f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_{propername}", ttH_series, binset, 
                                                                     weights=ttH_muRFvariations_series[propername], constant_scale=ttH_lumiscale)
            for yt in list(range(0, 601, 50)) + ["SM"]:
                fourtops_muRFweight = fourtops_weight_series[yt]*fourtops_muRFvariations_series[propername]
                fourtops_muRF_mountainrange[propername][yt] = make_histograms_pyr(f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_{propername}", fourtops_series, binset, 
                                                                                  weights=fourtops_muRFweight, constant_scale=fourtops_lumiscale)
                ttbar_muRFweight = ttbar_weight_series[yt]*ttbar_muRFvariations_series[propername]
                ttbar_muRF_mountainrange[propername][yt] = make_histograms_pyr(f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_{propername}", ttbar_series, binset, 
                                                                               weights=ttbar_muRFweight, constant_scale=ttbar_lumiscale)
        
        th1d_to_list = lambda hist: np.array([hist.GetBinContent(i) for i in range(1, hist.GetNbinsX()+1)])
        plotting_mountainrange = {}
        plotting_mountainrange["ttH"] = th1d_to_list(ttH_mountainrange)
        plotting_mountainrange["ttbar"] = {yt: th1d_to_list(ttbar_mountainrange[yt]) for yt in [200, 300, 400, "SM"]}
        plotting_mountainrange["tttt"]  = {yt: th1d_to_list(fourtops_mountainrange[yt]) for yt in [200, 300, 400, "SM"]}

        ### Ticks location
        ticks = ([i+0.5 for i in range(len(plotting_mountainrange["ttH"]))], [str(i+1) for i in range(len(plotting_mountainrange["ttH"]))])

        ### Nominal moutain range plot
        plt.figure(figsize=(10, 8), facecolor="white")
        plt.stairs(plotting_mountainrange["ttH"], label="ttHTobb", color="green", fill=True, alpha=0.2)
        plt.stairs(plotting_mountainrange["ttbar"]["SM"] + plotting_mountainrange["ttH"], \
                baseline=plotting_mountainrange["ttH"], \
                label="ttbar", color="red", fill=True, alpha=0.2)
        for yt in list(range(200, 401, 100)):
            plt.stairs(plotting_mountainrange["tttt"][yt], label=f"four tops $y_t = {yt}$", linewidth=1)
        plt.stairs(plotting_mountainrange["tttt"]["SM"], label=f"four tops $y_t = $ SM", linewidth=1, color="black")
        plt.yscale("log")
        plt.legend(loc="upper right")
        ylim = plt.ylim()
        plt.ylim([ylim[0]/10, ylim[1]*5])
        plt.xticks(*ticks)
        plt.title(f"$y_t$ network output, {luminosity} fb$^{{-1}}$, tttt cut at {tttt_cut}, ttH cut at {tth_cut}")
        plt.xlabel("$y_t$ network output bin")
        plt.ylabel("Event count")
        plt.savefig(TEMPLATE_DIR + f"/mountainrange_plot/mountainrange_plot_{tttt_cut:.2f}_{tth_cut:.2f}.png", bbox_inches="tight")
        plt.savefig(TEMPLATE_DIR + f"/mountainrange_plot/mountainrange_plot_{tttt_cut:.2f}_{tth_cut:.2f}.pdf", bbox_inches="tight")
        plt.close()

        figure_hist_array[tttt_cut_proto, tth_cut_proto].stairs(plotting_mountainrange["ttH"], label="ttHTobb", color="green", fill=True, alpha=0.2)
        figure_hist_array[tttt_cut_proto, tth_cut_proto].stairs(plotting_mountainrange["ttbar"]["SM"] + plotting_mountainrange["ttH"], \
                baseline=plotting_mountainrange["ttH"], \
                label="ttbar", color="red", fill=True, alpha=0.2)
        for yt in list(range(200, 401, 100)):
            figure_hist_array[tttt_cut_proto, tth_cut_proto].stairs(plotting_mountainrange["tttt"][yt], label=f"four tops $y_t = {yt}$", linewidth=1)
        figure_hist_array[tttt_cut_proto, tth_cut_proto].stairs(plotting_mountainrange["tttt"]["SM"], label=f"four tops $y_t = $ SM", linewidth=1, color="black")
        figure_hist_array[tttt_cut_proto, tth_cut_proto].set_title(f"{tttt_cut:.2f}, {tth_cut:.2f}")
        figure_hist_array[tttt_cut_proto, tth_cut_proto].axis("off")
        figure_hist_array[tttt_cut_proto, tth_cut_proto].set_yscale("log")

        ### tttt ratio plots with yt variance
        plt.figure(figsize=(10, 8), facecolor="white")
        for yt in list(range(200, 401, 100)):
            plt.stairs(plotting_mountainrange["tttt"][yt]/plotting_mountainrange["tttt"]["SM"], label=f"four tops $y_t = {yt}$", linewidth=1)
        plt.stairs(plotting_mountainrange["tttt"]["SM"]/plotting_mountainrange["tttt"]["SM"], label=f"four tops $y_t = $ SM", linewidth=1, color="black")
        plt.legend(loc="upper right")
        ylim = plt.ylim()
        ylim = [0, 5]
        plt.ylim([ylim[0], ylim[1]+2])
        plt.xticks(*ticks)
        plt.title(f"$y_t$ network output from $t\\bar{{t}}t\\bar{{t}}$, {luminosity} fb$^{{-1}}$, tttt cut at {tttt_cut}, ttH cut at {tth_cut}")
        plt.xlabel("$y_t$ network output bin")
        plt.ylabel("$t\\bar{{t}}t\\bar{{t}} (y_t)$ / $t\\bar{{t}}t\\bar{{t}} (SM)$")
        plt.savefig(TEMPLATE_DIR + f"/mountainrange_normalised/mountainrange_normalised_{tttt_cut:.2f}_{tth_cut:.2f}.png", bbox_inches="tight")
        plt.savefig(TEMPLATE_DIR + f"/mountainrange_normalised/mountainrange_normalised_{tttt_cut:.2f}_{tth_cut:.2f}.pdf", bbox_inches="tight")
        plt.close()

        ### ttbar ratio plots with yt variance
        plt.figure(figsize=(10, 8), facecolor="white")
        for yt in list(range(200, 401, 100)):
            plt.stairs(plotting_mountainrange["ttbar"][yt]/plotting_mountainrange["ttbar"]["SM"], label=f"ttbar $y_t = {yt}$", linewidth=1)
        plt.stairs(plotting_mountainrange["ttbar"]["SM"]/plotting_mountainrange["ttbar"]["SM"], label=f"ttbar $y_t = $ SM", linewidth=1, color="black")
        plt.legend(loc="upper right")
        plt.ylim([0.9, 1.2])
        plt.xticks(*ticks)
        plt.title(f"$y_t$ network output from $t\\bar{{t}}$, {luminosity} fb$^{{-1}}$, tttt cut at {tttt_cut}, ttH cut at {tth_cut}")
        plt.xlabel("$y_t$ network output bin")
        plt.ylabel("$t\\bar{{t}} (y_t)$ / $t\\bar{{t}} (SM)$")
        plt.savefig(TEMPLATE_DIR + f"/ttbar_mountainrange_normalised/ttbar_mountainrange_normalised_{tttt_cut:.2f}_{tth_cut:.2f}.png", bbox_inches="tight")
        plt.savefig(TEMPLATE_DIR + f"/ttbar_mountainrange_normalised/ttbar_mountainrange_normalised_{tttt_cut:.2f}_{tth_cut:.2f}.pdf", bbox_inches="tight")
        plt.close()

        ### ttbar difference
        plt.figure(figsize=(10, 8), facecolor="white")
        for yt in list(range(200, 401, 100)):
            plt.stairs(plotting_mountainrange["ttbar"][yt]-plotting_mountainrange["ttbar"]["SM"], label=f"ttbar $y_t = {yt}$", linewidth=1)
        plt.hlines(0, 0, len(plotting_mountainrange["ttbar"]["SM"]), label="ttbar $y_t = $ SM", linewidth=1, color="black")
        plt.legend(loc="upper right")
        plt.xticks(*ticks)
        plt.title(f"$y_t$ network output from $t\\bar{{t}}$, {luminosity} fb$^{{-1}}$, tttt cut at {tttt_cut}, ttH cut at {tth_cut}")
        plt.xlabel("$y_t$ network output bin")
        plt.ylabel("$t\\bar{{t}} (y_t) - t\\bar{{t}} (SM)$")
        plt.savefig(TEMPLATE_DIR + f"/ttbar_mountainrange_difference/ttbar_mountainrange_difference_{tttt_cut:.2f}_{tth_cut:.2f}.png", bbox_inches="tight")
        plt.savefig(TEMPLATE_DIR + f"/ttbar_mountainrange_difference/ttbar_mountainrange_difference_{tttt_cut:.2f}_{tth_cut:.2f}.pdf", bbox_inches="tight")
        plt.close()

        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}"] = ttH_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jesUp"]   = ttH_jesup_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jesDown"] = ttH_jesdown_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jerUp"]   = ttH_jerup_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_jerDown"] = ttH_jerdown_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_isrUp"]   = ttH_ISRup_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_isrDown"] = ttH_ISRdown_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_fsrUp"]   = ttH_FSRup_mountainrange
        outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_fsrDown"] = ttH_FSRdown_mountainrange

        for yt in list(range(0, 601, 50)) + ["SM"]:
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}"] = fourtops_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}"] = ttbar_mountainrange[yt]
            
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesUp"]   = fourtops_jesup_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesDown"] = fourtops_jesdown_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerUp"]   = fourtops_jerup_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerDown"] = fourtops_jerdown_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrUp"]   = fourtops_ISRup_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrDown"] = fourtops_ISRdown_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrUp"]   = fourtops_FSRup_mountainrange[yt]
            outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrDown"] = fourtops_FSRdown_mountainrange[yt]

            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesUp"]   = ttbar_jesup_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jesDown"] = ttbar_jesdown_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerUp"]   = ttbar_jerup_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_jerDown"] = ttbar_jerdown_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrUp"]   = ttbar_ISRup_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_isrDown"] = ttbar_ISRdown_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrUp"]   = ttbar_FSRup_mountainrange[yt]
            outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_fsrDown"] = ttbar_FSRdown_mountainrange[yt]

        for propername in muRF_variations_dict.keys():
            outfile[f"ttH_{tttt_cut:.2f}_{tth_cut:.2f}_{propername}"]   = ttH_muRF_mountainrange[propername]
            for yt in list(range(0, 601, 50)) + ["SM"]:
                outfile[f"tttt_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_{propername}"] = fourtops_muRF_mountainrange[propername][yt]
                outfile[f"ttbar_{yt}_{tttt_cut:.2f}_{tth_cut:.2f}_{propername}"] = ttbar_muRF_mountainrange[propername][yt]

        data_obs_hist = ttbar_mountainrange["SM"].Clone()
        data_obs_hist.Add(ttH_mountainrange)
        data_obs_hist.Add(fourtops_mountainrange["SM"])
        outfile[f"data_obs_{tttt_cut:.2f}_{tth_cut:.2f}"] = data_obs_hist

outfile.close()

figure_hist_collection.savefig(TEMPLATE_DIR + f"/mountainrange_plot_meta.png", bbox_inches="tight")
figure_hist_collection.savefig(TEMPLATE_DIR + f"/mountainrange_plot_meta.pdf", bbox_inches="tight")

with open("README.txt", 'w') as readmefile:
    readmefile.write(f"Calculated from {args.inputdir}")