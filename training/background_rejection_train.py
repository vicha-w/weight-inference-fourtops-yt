import keras
from keras.layers import Dense, BatchNormalization, Input, Dropout
from keras.models import Model
import tensorflow as tf
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import glob
import argparse
import os
import pickle

parser = argparse.ArgumentParser()
parser.add_argument("neurons", type=int, nargs='+')
parser.add_argument("--dropout-prob", type=float, dest="dropout_prob", default=0.1)
args = parser.parse_args()

filelist = glob.glob(f"/work/home/vwachira/CMSSW_14_1_0_pre5/src/fourtops_yukawa/processed_csv/tttt_ytSM/*.csv")
tttt_df = pd.concat([pd.read_csv(f) for f in filelist])

ttbar_df = pd.read_csv("/work/home/vwachira/CMSSW_14_1_0_pre5/src/fourtops_yukawa/processed_csv/ttbar/ttbar_isrfsr_nominal.csv")

ttH_df = pd.concat([pd.read_csv(f) for f in glob.glob("/work/home/vwachira/CMSSW_14_1_0_pre5/src/fourtops_yukawa/processed_csv/ttH/*.csv")])

def lepton_cut(df:pd.DataFrame):
    return df[df["FTALepton1_charge"]*df["FTALepton2_charge"]<0]

tttt_df = lepton_cut(tttt_df)
ttbar_df = lepton_cut(ttbar_df)
ttH_df = lepton_cut(ttH_df)

tttt_df["target_tttt"] = np.ones(len(tttt_df))
ttbar_df["target_tttt"] = np.zeros(len(ttbar_df))
ttH_df["target_tttt"] = np.zeros(len(ttH_df))

tttt_df["target_ttbar"] = np.zeros(len(tttt_df))
ttbar_df["target_ttbar"] = np.ones(len(ttbar_df))
ttH_df["target_ttbar"] = np.zeros(len(ttH_df))

tttt_df["target_ttH"] = np.zeros(len(tttt_df))
ttbar_df["target_ttH"] = np.zeros(len(ttbar_df))
ttH_df["target_ttH"] = np.ones(len(ttH_df))


input_columns = [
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

tttt_df = tttt_df.sample(frac = 1., random_state=42)
ttbar_df    = ttbar_df.sample(frac = 1., random_state=42)
ttH_df      = ttH_df.sample(frac = 1., random_state=42)

TRAINING_EVENTS = 150000
train_pd = pd.concat([tttt_df.iloc[:TRAINING_EVENTS], ttbar_df.iloc[:TRAINING_EVENTS], ttH_df.iloc[:TRAINING_EVENTS]])
test_pd  = pd.concat([tttt_df.iloc[TRAINING_EVENTS:], ttbar_df.iloc[TRAINING_EVENTS:], ttH_df.iloc[TRAINING_EVENTS:]])
train_pd = train_pd.sample(frac=1, random_state=42)
test_pd  = test_pd.sample(frac=1, random_state=42)

train_target = train_pd[["target_tttt", "target_ttbar", "target_ttH"]].to_numpy()
test_target  = test_pd[["target_tttt", "target_ttbar", "target_ttH"]].to_numpy()

print(f"Building model with {args.neurons} neurons...")
def build_model(neurons, dropout_prob=0.1, learning_rate=0.001):
    input_layer = Input((len(input_columns),))
    batchnorm_layer = BatchNormalization()(input_layer)
    dense = Dense(neurons[0], activation="relu")(batchnorm_layer)
    if dropout_prob > 0.0: dropout = Dropout(dropout_prob)(dense)
    for n in neurons[1:]:
        dense = Dense(n, activation="relu")(dropout if dropout_prob > 0.0 else dense)
        if dropout_prob > 0.0: dropout = Dropout(dropout_prob)(dense)
    output_layer = Dense(3, activation="softmax")(dropout if dropout_prob > 0.0 else dense)

    model = Model(inputs=input_layer, outputs=output_layer)

    optimizer = tf.keras.optimizers.Adam(learning_rate=learning_rate)
    model.compile(loss="categorical_crossentropy", optimizer=optimizer)
    return model

model = build_model(args.neurons, learning_rate=0.05)

print("Model built. Starting training...")

dirpathname = "model_" + '_'.join([str(n) for n in args.neurons])
dirpathname += f"_{args.dropout_prob:.2f}"
os.makedirs(dirpathname, exist_ok=True)

history = model.fit(train_pd[input_columns], train_target, epochs=50, validation_data=(test_pd[input_columns], test_target), batch_size=500,
                    callbacks=[
                        keras.callbacks.EarlyStopping(patience=5), 
                        keras.callbacks.ModelCheckpoint(dirpathname + "/model_best.keras", save_best_only=True)
                        ]
                    )

model.save(dirpathname + "/model_last.keras")
with open(dirpathname + "/history.p", "wb") as history_file: 
    pickle.dump(history, history_file)
    

print("Model and history files saved.")
print("Preparing overtraining checks...")

model_best = keras.models.load_model(dirpathname + "/model_best.keras")

def generate_predictions(model, tag):
    prediction_train = model.predict(train_pd[input_columns])
    prediction_test  = model.predict(test_pd[input_columns])

    plt.figure(figsize=(20, 8))
    for n, proc in enumerate(["tttt", "ttbar", "ttH"]):
        plt.subplot(1, 3, n+1)
        plt.hist(prediction_train[:, n][train_pd["target_tttt"]==1],  bins=50, range=(0, 1), density=True, histtype="step", color="red", label="tttt training", linestyle="--")
        plt.hist(prediction_train[:, n][train_pd["target_ttbar"]==1], bins=50, range=(0, 1), density=True, histtype="step", color="blue", label="ttbar training", linestyle="--")
        plt.hist(prediction_train[:, n][train_pd["target_ttH"]==1],   bins=50, range=(0, 1), density=True, histtype="step", color="green", label="ttH training", linestyle="--")
        plt.hist(prediction_test[:, n][test_pd["target_tttt"]==1],  bins=50, range=(0, 1), density=True, histtype="step", color="red", label="tttt testing")
        plt.hist(prediction_test[:, n][test_pd["target_ttbar"]==1], bins=50, range=(0, 1), density=True, histtype="step", color="blue", label="ttbar testing")
        plt.hist(prediction_test[:, n][test_pd["target_ttH"]==1],   bins=50, range=(0, 1), density=True, histtype="step", color="green", label="ttH testing")
        plt.legend()
        plt.title(f"{proc} node")
    plt.suptitle(f"Output distributions from {tag} model")
    plt.savefig(dirpathname + f"/output_distribution_{tag}.png", bbox_inches="tight")
    plt.savefig(dirpathname + f"/output_distribution_{tag}.pdf", bbox_inches="tight")
    plt.close()

    hist_to_pickle = {}
    for target_name in ["target_tttt", "target_ttbar", "target_ttH"]:
        hist_to_pickle[target_name] = {}
        for n, proc in enumerate(["tttt", "ttbar", "ttH"]):
            hist_to_pickle[target_name][proc] = {}
            hist_train, _ = np.histogram(prediction_train[:, n][train_pd[target_name]==1], bins=1000, range=(0, 1), density=True)
            hist_test,  _ = np.histogram(prediction_test[:, n][test_pd[target_name]==1], bins=1000, range=(0, 1), density=True)
            hist_to_pickle[target_name][proc]["train"] = hist_train
            hist_to_pickle[target_name][proc]["test"] = hist_test

    with open(dirpathname + f"/histograms_{tag}.p", "wb") as histogram_pickle:
        pickle.dump(hist_to_pickle, histogram_pickle)
    
    signal_yield_count = []
    for tttt_cut_proto in range(0, 10):
        tttt_cut = tttt_cut_proto/10
        for tth_cut_proto in range(0, 10-tttt_cut_proto):
            tth_cut = tth_cut_proto/10

            res = [tttt_cut, tth_cut]
            cut_func = lambda p: (p[:, 0] >= tttt_cut) & (p[:, 0] < tttt_cut + 0.1) & (p[:, 2] >= tth_cut) & (p[:, 2] < tth_cut + 0.1) 
            res.append(prediction_train[:, 0][cut_func(prediction_train)].shape[0])
            for target in ["target_tttt", "target_ttbar", "target_ttH"]:
                res.append(prediction_train[:, 0][cut_func(prediction_train) & (train_pd[target]==1)].shape[0])
            res.append(prediction_test[:, 0][cut_func(prediction_test)].shape[0])
            for target in ["target_tttt", "target_ttbar", "target_ttH"]:
                res.append(prediction_test[:, 0][cut_func(prediction_test) & (test_pd[target]==1)].shape[0])
            signal_yield_count.append(res)
    
    signal_yield_count_df = pd.DataFrame(signal_yield_count, 
                                         columns=["tttt_cut", "ttH_cut", 
                                                  "event_count_train", "event_count_tttt_train", "event_count_ttbar_train", "event_count_tth_train", 
                                                  "event_count_test", "event_count_tttt_test", "event_count_ttbar_test", "event_count_tth_test"]
                                        )
    signal_yield_count_df.to_csv(dirpathname + f"/signal_yield_count_{tag}.csv")

generate_predictions(model, tag="last")
generate_predictions(model_best, tag="best")
