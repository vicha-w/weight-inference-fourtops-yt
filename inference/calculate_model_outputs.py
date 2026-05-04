import keras
from keras.layers import Input, BatchNormalization, Dense, Activation
from keras.models import Model
import tensorflow as tf
import numpy as np
import pandas as pd
import itertools
import pickle
import tqdm
import argparse

parser = argparse.ArgumentParser()
parser.add_argument("filename")
parser.add_argument("outfilename")
parser.add_argument("--ttbar", action="store_true")
parser.add_argument("--ytmodel", default="/Users/top/Documents/ttx_v2/low_vs_high_model_29052025.keras")
parser.add_argument("--classifier", default="/Users/top/Documents/ttx_v2/classifier_models_30062025/models/model_50_100_100_0.10/model_best.keras")

args = parser.parse_args()

yt_model = keras.models.load_model(args.ytmodel)

ytmodel_input = [
    "aplanarity_mbblljj", "aplanarity", "circularity_mbblljj", "circularity",
    "deltaR_bl1", "deltaR_bl2", "deltaR_blbl", "deltaR_blm", "deltaR_blp", "dphi_ll", "dphibb",
    "dphijet12", "dphijet13", "dphijet14", "dphijet23", "dphijet24", "dRjet12", "dRjet13", "dRjet14",
    "FTAJet1_pt", "FTAJet2_pt", "FTAJet3_pt", "FTAJet4_pt", "FTALepton_dRll", "FTALepton1_pt",
    "H_nom", "HT_nom", "HTb", "isotropy_mbblljj", "isotropy", "m_bb4j", "m_bblljj", "m_blbl",
    "mass_j12", "mass_j13", "mass_j14", "MET_pt", "n_fatjets", 
    "shapeC_mbblljj", "shapeC", "shapeD_mbblljj", "shapeD", "sphericity_mbblljj", "sphericity"
]

classification_input = [
    "alphaT_mbblljj", "alphaT", "aplanarity_mbblljj", "aplanarity", "circularity", 
    "deltaR_bl1", "deltaR_bl2", "deltaR_blbl", "deltaR_blm", "deltaR_blp",
    "dphi_ll", "dphibb", "dphijet12", "dphijet13", "dphijet14", "dphijet23", 
    "dRbb", "dRjet12", "dRjet13", "dRjet14", "dRjet23", "dRjet24", 
    "fatjetmass", "fatjetpt", "fatjetptrat",
    "FTAJet1_btag", "FTAJet1_pt", "FTAJet2_btag", "FTAJet2_pt", 
    "FTAJet3_btag_btagsorted", "FTAJet3_btag", "FTAJet3_pt", "FTAJet4_pt",
    "FTALepton_dRll", "H_nom", "HT_nom", "HTb", "HTH_nom", "HTRat_nom", 
    "isotropy", "m_bb4j", "m_bblljj", "m_blbl", "mass_j12", "mass_j13", "mass_j14", 
    "MET_pt", "n_fatjets", "nBJets", "nJets", 
    "shapeC_mbblljj", "shapeC", "shapeD_mbblljj", "shapeD", "sphericity_mbblljj", "sphericity"
]

classification_model = keras.models.load_model(args.classifier)

df = pd.read_csv(args.filename, comment='#')
df = df[df["FTALepton1_charge"]*df["FTALepton2_charge"]<0]

df["ytmodel_output"] = yt_model.predict(df[ytmodel_input])
df["ytmodel_likelihood_ratio"] = (1-df["ytmodel_output"])/df["ytmodel_output"]

classification_output = classification_model.predict(df[classification_input])
df["classification_output"] = classification_output[:, 0]
df["classification_output_ttbar"] = classification_output[:, 1]
df["classification_output_ttH"] = classification_output[:, 2]
    
muRF_and_radiation_weights = [
    "MEweight_murDown_mufDown",
    "MEweight_murDown_mufNominal",
    "MEweight_murDown_mufUp",
    "MEweight_murNominal_mufDown",
    "MEweight_murNominal_mufNominal",
    "MEweight_murNominal_mufUp",
    "MEweight_murUp_mufDown",
    "MEweight_murUp_mufNominal",
    "MEweight_murUp_mufUp",
    "PSweight_ISRUp_FSRNominal",
    "PSweight_ISRNominal_FSRUp",
    "PSweight_ISRDown_FSRNominal",
    "PSweight_ISRNominal_FSRDown"
]

add_columns = []
for col in muRF_and_radiation_weights:
    if col in df.columns: add_columns.append(col)

final_columns = ["nJets", "nBJets", "isElEl", "isElMu", "isMuMu", "classification_output", "classification_output_ttbar", "classification_output_ttH", "ytmodel_output", "ytmodel_likelihood_ratio"] + add_columns

if args.ttbar:
    output_df = pd.DataFrame()
    for column in final_columns: output_df[column] = df[column]
    for yt in list(range(0, 601, 50)) + ["sm"]: output_df[f"weights_yt_{yt}"] = df[f"hathor_wyt_{yt}"]
else:
    final_columns += [f"weights_yt_{yt}" for yt in range(0, 601, 50)] + ["weights_yt_sm"]
    output_df = df[final_columns]

outputname = args.outfilename

with open(outputname, 'w') as outfileobj:
    outfileobj.write(f"# Using yt model {args.ytmodel}\n")
    outfileobj.write(f"# Using classifier model {args.classifier}\n")
    output_df.to_csv(outfileobj, index=False)
