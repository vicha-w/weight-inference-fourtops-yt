import keras
from keras.layers import Dense, BatchNormalization, Input, Dropout, Concatenate
from keras.models import Model
import tensorflow as tf
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import pickle
import glob
#from scipy.stats import chisquare, ks_2samp
import argparse
import os
import yaml

parser = argparse.ArgumentParser()
parser.add_argument("neurons", type=int, nargs='+')
parser.add_argument("--dropout-prob", type=float, dest="dropout_prob", default=0.1)
#parser.add_argument("--cut-at-3", dest="cut_at_three", action="store_true")
args = parser.parse_args()

WEIGHT_CUT = 3 #if args.cut_at_three else 1.6

tttt_df = {}

# The code below may be adjusted based on the tttt samples generated.
# You may have tttt samples generated at different y_t values at different paths.
# In this case, you should adjust the paths and import accordingly.
# The high-weight/low-weight category is determined by the weight ratio between
# y_t = 600 versus y_t = 400.

for yt in ["SM", 400, 800, 1600, 50]:
    filelist = glob.glob(f"/work/home/vwachira/CMSSW_14_1_0_pre5/src/fourtops_yukawa/processed_csv/tttt_yt{yt}/*.csv")
    tttt_df[yt] = pd.concat([pd.read_csv(f) for f in filelist])
    tttt_df[yt] = tttt_df[yt][tttt_df[yt]["FTALepton1_charge"]*tttt_df[yt]["FTALepton2_charge"]<0]
    tttt_df[yt]["target"] = (tttt_df[yt]["weights_yt_600"] / tttt_df[yt]["weights_yt_400"] > WEIGHT_CUT)*1

tttt_df_highweights = pd.concat([tttt_df[k][tttt_df[k]["target"] == 1] for k in tttt_df.keys()])
tttt_df_lowweights  = pd.concat([tttt_df[k][tttt_df[k]["target"] == 0] for k in tttt_df.keys()])
tttt_df_lowweights = tttt_df_lowweights.sample(frac=1)
tttt_df_highweights = tttt_df_highweights.sample(frac=1)

print(f"Using high weight cut at {WEIGHT_CUT}")
print(f"High weighted dataset has {len(tttt_df_highweights)} events")
print(f"Low weighted dataset has {len(tttt_df_lowweights)} events")

SAMPLE_CUT = 75000 if WEIGHT_CUT == 1.6 else 250000
tttt_training = pd.concat([tttt_df_lowweights.iloc[:SAMPLE_CUT], tttt_df_highweights.iloc[:SAMPLE_CUT]])
tttt_testing = pd.concat([tttt_df_lowweights.iloc[SAMPLE_CUT:], tttt_df_highweights.iloc[SAMPLE_CUT:]])

input_variables = [
    "aplanarity_mbblljj", "aplanarity", "circularity_mbblljj", "circularity", "deltaR_bl1", "deltaR_bl2", "deltaR_blbl", "deltaR_blm", "deltaR_blp",
    "dphi_ll", "dphibb", "dphijet12", "dphijet13", "dphijet14", "dphijet23", "dphijet24",
    "dRjet12", "dRjet13", "dRjet14", "FTAJet1_pt", "FTAJet2_pt", "FTAJet3_pt", "FTAJet4_pt", "FTALepton_dRll", "FTALepton1_pt",
    "H_nom", "HT_nom", "HTb", "isotropy_mbblljj", "isotropy", "m_bb4j", "m_bblljj", "m_blbl",
    "mass_j12", "mass_j13", "mass_j14", "MET_pt", "n_fatjets",
    "shapeC_mbblljj", "shapeC", "shapeD_mbblljj", "shapeD", "sphericity_mbblljj", "sphericity"
]

print(f"Building model with {args.neurons} neurons...")
def build_model(neurons, dropout_prob=0.1):
    input_layer = Input((len(input_variables),))
    batchnorm_layer = BatchNormalization()(input_layer)
    dense = Dense(neurons[0], activation="tanh")(batchnorm_layer)
    dropout = Dropout(dropout_prob)(dense)
    for n in neurons[1:]:
        dense = Dense(n, activation="tanh")(dropout)
        dropout = Dropout(dropout_prob)(dense)
    output_layer = Dense(1, activation="sigmoid")(dropout)

    model = Model(inputs=input_layer, outputs=output_layer)
    model.compile(loss="binary_crossentropy", optimizer="adamw")
    return model

model = build_model(args.neurons, dropout_prob=args.dropout_prob)

print("Model built. Starting training...")
history = model.fit(tttt_training[input_variables], tttt_training["target"], 
                    validation_data=(tttt_testing[input_variables], tttt_testing["target"]),
                    callbacks=[
                        keras.callbacks.EarlyStopping(patience=3),
                    ],
                    epochs=60, batch_size=500)

dirpathname = "models/model_" + '_'.join([str(n) for n in args.neurons])
dirpathname += f"_{args.dropout_prob:.2f}_{WEIGHT_CUT:.1f}"
os.makedirs(dirpathname, exist_ok=True)
model.save(dirpathname + "/model.keras")
with open(dirpathname + "/history.p", "wb") as history_file: 
    pickle.dump(history, history_file)

print("Model and history files saved.")
print("Preparing overtraining checks...")

training_lowweight_predictions  = model.predict(tttt_training[tttt_training["target"]==0][input_variables])
training_highweight_predictions = model.predict(tttt_training[tttt_training["target"]==1][input_variables])
testing_lowweight_predictions  = model.predict(tttt_testing[tttt_testing["target"]==0][input_variables])
testing_highweight_predictions = model.predict(tttt_testing[tttt_testing["target"]==1][input_variables])

plt.figure(figsize=(10, 8))
plt.hist(training_lowweight_predictions,  bins=50, range=(0, 1), histtype="step", density=True, color="#6982ff", linestyle="--", label="training low weights")
plt.hist(training_highweight_predictions, bins=50, range=(0, 1), histtype="step", density=True, color="#ff6969", linestyle="--", label="training high weights")
plt.hist(testing_lowweight_predictions,   bins=50, range=(0, 1), histtype="step", density=True, color="blue", label="testing low weights")
plt.hist(testing_highweight_predictions,  bins=50, range=(0, 1), histtype="step", density=True, color="red", label="testing high weights")
plt.legend()
plt.xlabel("$y_t$ model output")
plt.ylabel("Normalised count")
plt.title("Output distribution with " + ", ".join([str(n) for n in args.neurons]) + f" neurons, {args.dropout_prob:.2f} dropout, and {WEIGHT_CUT:.1f} high weight cut")
plt.savefig(dirpathname + "/output_distribution_train_vs_test.png", bbox_inches="tight")
plt.savefig(dirpathname + "/output_distribution_train_vs_test.pdf", bbox_inches="tight")
plt.close()

predictions_main = model.predict(tttt_df["SM"][input_variables])

plt.figure(figsize=(10, 8))
plt.hist(predictions_main, weights=tttt_df["SM"]["weights_yt_sm"], bins=100, range=(0, 1), histtype="step", label="SM", density=True, color="black")
for yt, colour in zip([50, 200, 400, 600], ["#ff0000", "#0800FF", "#008CFF", "#65B9FE"]):
    plt.hist(predictions_main, weights=tttt_df["SM"][f"weights_yt_{yt}"], bins=100, range=(0, 1), histtype="step", label=f"$y_t = {yt}$", density=True, color=colour)
plt.legend()
plt.xlabel("$y_t$ model output")
plt.ylabel("Normalised count")
plt.title("Output distribution with " + ", ".join([str(n) for n in args.neurons]) + f" neurons, {args.dropout_prob:.2f} dropout, and {WEIGHT_CUT:.1f} high weight cut")
plt.savefig(dirpathname + "/output_distribution_yt.png", bbox_inches="tight")
plt.savefig(dirpathname + "/output_distribution_yt.pdf", bbox_inches="tight")
plt.close()

hist_train_lowweight,  _ = np.histogram(training_lowweight_predictions,  bins=100, range=(0, 1), density=True)
hist_train_highweight, _ = np.histogram(training_highweight_predictions, bins=100, range=(0, 1), density=True)
hist_test_lowweight,   _ = np.histogram(testing_lowweight_predictions,   bins=100, range=(0, 1), density=True)
hist_test_highweight,  _ = np.histogram(testing_highweight_predictions,  bins=100, range=(0, 1), density=True)

def similarity_index(hist_a, hist_b, bins=100):
    return float(sum(np.min([hist_a, hist_b], axis=0))/bins)

similarity_lowweight  = similarity_index(hist_train_lowweight, hist_test_lowweight)
similarity_highweight = similarity_index(hist_train_highweight, hist_test_highweight)
similarity_train      = similarity_index(hist_train_lowweight, hist_train_highweight)
similarity_test       = similarity_index(hist_test_lowweight, hist_test_highweight)

print("Calculating optimal cuts...")

central_cut_bin = 0
bin_diff = 100
for i in range(100):
    #print(hist_test_highweight[i], hist_test_lowweight[i], abs(hist_test_highweight[i] - hist_test_lowweight[i]))
    if hist_test_highweight[i] < 1 or hist_test_lowweight[i] < 1: continue
    if abs(hist_test_highweight[i] - hist_test_lowweight[i]) < bin_diff:
        bin_diff = abs(hist_test_highweight[i] - hist_test_lowweight[i])
        central_cut_bin = i
low_cut_bins  = [0, 0]
high_cut_bins = [0, 0]
low_yields = np.sum(hist_test_lowweight[0:central_cut_bin+1])
high_yields = np.sum(hist_test_lowweight[central_cut_bin+1:])

accumulator = 0
for i in range(100):
    accumulator += hist_test_lowweight[i]
    if accumulator > low_yields / 3 and low_cut_bins[0] == 0: low_cut_bins[0] = i
    elif accumulator > low_yields * 2 / 3 and low_cut_bins[1] == 0: 
        low_cut_bins[1] = i
        break

accumulator = 0
for i in range(central_cut_bin, 100):
    accumulator += hist_test_lowweight[i]
    if accumulator > high_yields / 3 and high_cut_bins[0] == 0: high_cut_bins[0] = i
    elif accumulator > high_yields * 2 / 3 and high_cut_bins[1] == 0: 
        high_cut_bins[1] = i
        break

recommended_cut = [0, low_cut_bins[0]/100, low_cut_bins[1]/100, central_cut_bin/100, high_cut_bins[0]/100, high_cut_bins[1]/100, 1]
recommended_cut_bins = [0, low_cut_bins[0], low_cut_bins[1], central_cut_bin, high_cut_bins[0], high_cut_bins[1], 1]
recommended_cut_yields = [
    np.sum(hist_test_highweight[recommended_cut_bins[i]:recommended_cut_bins[i+1]])/np.sum(hist_test_lowweight[recommended_cut_bins[i]:recommended_cut_bins[i+1]]) for i in range(6)
]
recommended_cut_yields = np.array(recommended_cut_yields)

plt.figure(figsize=(10, 8))
plt.hist(predictions_main, weights=tttt_df["SM"]["weights_yt_sm"], bins=recommended_cut, histtype="step", label="SM", density=True, color="black")
for yt, colour in zip([50, 200, 400, 600], ["#ff0000", "#0800FF", "#008CFF", "#65B9FE"]):
    plt.hist(predictions_main, weights=tttt_df["SM"][f"weights_yt_{yt}"], bins=recommended_cut, histtype="step", label=f"$y_t = {yt}$", density=True, color=colour)
plt.legend()
plt.xlabel("$y_t$ model output")
plt.ylabel("Normalised count")
plt.title("Output distribution with " + ", ".join([str(n) for n in args.neurons]) + f" neurons, {args.dropout_prob:.2f} dropout, and {WEIGHT_CUT:.1f} high weight cut")
plt.savefig(dirpathname + "/output_distribution_yt_optimal_cuts.png", bbox_inches="tight")
plt.savefig(dirpathname + "/output_distribution_yt_optimal_cuts.pdf", bbox_inches="tight")
plt.close()

hist_prediction_yt = {}
hist_prediction_yt["SM"], _ = np.histogram(np.reshape(predictions_main, (-1,)), bins=recommended_cut, weights=tttt_df["SM"]["weights_yt_sm"], density=True)
for yt in [50, 200, 400, 600]:
    hist_prediction_yt[yt], _ = np.histogram(np.reshape(predictions_main, (-1,)), bins=recommended_cut, weights=tttt_df["SM"][f"weights_yt_{yt}"], density=True)

plt.figure(figsize=(10, 8))
plt.stairs(hist_prediction_yt["SM"]/hist_prediction_yt["SM"], recommended_cut, color="black", label="SM")
for yt, colour in zip([50, 200, 400, 600], ["#ff0000", "#0800FF", "#008CFF", "#65B9FE"]):
    plt.stairs(hist_prediction_yt[yt]/hist_prediction_yt["SM"], recommended_cut, color=colour, label=f"$y_t = {yt}$")
plt.legend()
plt.xlabel("$y_t$ model output")
plt.ylabel("Normalised count")
plt.title("Output distribution with " + ", ".join([str(n) for n in args.neurons]) + f" neurons, {args.dropout_prob:.2f} dropout, and {WEIGHT_CUT:.1f} high weight cut, normalised to SM")
plt.savefig(dirpathname + "/output_distribution_yt_optimal_cuts_normalised.png", bbox_inches="tight")
plt.savefig(dirpathname + "/output_distribution_yt_optimal_cuts_normalised.pdf", bbox_inches="tight")
plt.close()

recommended_cut_yields_yt = {yt: [float(n) for n in hist_prediction_yt[yt]] for yt in ["SM", 50, 200, 400, 600]}
recommended_cut_yields_ytratio = {yt: [float(n) for n in hist_prediction_yt[yt]/hist_prediction_yt["SM"]] for yt in [50, 200, 400, 600]}

final_results = {
    "low_weight_overtraining": similarity_lowweight,
    "high_weight_overtraining": similarity_highweight,
    "low_vs_high_training": similarity_train,
    "low_vs_high_testing": similarity_test,
    "recommended_cut": recommended_cut,
    "recommended_cut_yields": [float(num) for num in recommended_cut_yields],
    "recommended_cut_yields_yt": recommended_cut_yields_yt,
    "recommended_cut_yields_ytratio": recommended_cut_yields_ytratio,
    "neurons": args.neurons,
    "dropout": args.dropout_prob,
    "high_weight_cut": WEIGHT_CUT,
    "input_variables": input_variables
}

with open(dirpathname + "/final_results.yaml", 'w') as yaml_file:
    yaml.dump(final_results, yaml_file)