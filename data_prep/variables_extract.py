import uproot
import numpy as np
import pandas as pd
import argparse
import vector
import itertools
import tqdm
import math

parser = argparse.ArgumentParser()
parser.add_argument("filename")
parser.add_argument("outfilename")
parser.add_argument("--uncvariant", default="nominal", choices=["nominal", "jesTotalUp", "jesTotalDown", "jerUp", "jerDown"])
parser.add_argument("--ttbar-weight", action="store_true")

args = parser.parse_args()
UNCVARIANT = args.uncvariant
HATHOR_WEIGHT_PATH = ""

if args.ttbar_weight:
    ttbar_hathor_df = pd.read_csv(HATHOR_WEIGHT_PATH)

import_columns = [
    "tightMuons_pt", "tightMuons_eta", "tightMuons_phi", "tightMuons_mass", "tightMuons_charge",
    "tightElectrons_pt", "tightElectrons_eta", "tightElectrons_phi", "tightElectrons_mass", "tightElectrons_charge",
    f"nselectedJets_{UNCVARIANT}", f"nselectedBJets_{UNCVARIANT}",
    f"selectedJets_{UNCVARIANT}_pt", f"selectedJets_{UNCVARIANT}_eta", f"selectedJets_{UNCVARIANT}_phi", f"selectedJets_{UNCVARIANT}_mass",
    f"selectedJets_{UNCVARIANT}_btagDeepFlavB",
    f"selectedBJets_{UNCVARIANT}_pt", f"selectedBJets_{UNCVARIANT}_eta", f"selectedBJets_{UNCVARIANT}_phi", f"selectedBJets_{UNCVARIANT}_mass",
    f"selectedNonBJets_{UNCVARIANT}_pt", f"selectedNonBJets_{UNCVARIANT}_eta", f"selectedNonBJets_{UNCVARIANT}_phi", f"selectedNonBJets_{UNCVARIANT}_mass",
    "MET_pt",
    "weights_yt_sm"
]
import_columns += [f"weights_yt_{num}" for num in range(0, 601, 50)]
if UNCVARIANT == "nominal":
    import_columns += [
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

print("Importing file")

EVENT_CUT = f"(nselectedJets_{UNCVARIANT}>=4) & (nselectedBJets_{UNCVARIANT}>=2)"
fourtops_file = uproot.open(args.filename)
fourtops_tree = fourtops_file["Friends"]
fourtops_np   = fourtops_tree.arrays(import_columns, cut=EVENT_CUT, library="np")

fourtops_pd = pd.DataFrame()

if args.ttbar_weight:
    print("Obtaining Hathor weights")
    highest_delta_rapidity = ttbar_hathor_df["rapidity"].max()
    lowest_delta_rapidity = ttbar_hathor_df["rapidity"].min()
    for yt in np.arange(0, 601, 50):
        fourtops_np[f"hathor_wyt_{yt}"] = []
    fourtops_np["hathor_wyt_sm"] = []
    genpart_collections = fourtops_tree.arrays(["genParticles_pt", "genParticles_eta", "genParticles_phi", "genParticles_mass", "genParticles_pdgId", "genParticles_genPartIdxMother"], library="np", how=list, cut=EVENT_CUT)
    for ptlist, etalist, philist, masslist, pdgidlist, motherlist in tqdm.tqdm(zip(*genpart_collections), total=len(genpart_collections[0])):
        parton1_id = pdgidlist[0]
        parton2_id = pdgidlist[1]
        top1_vec = vector.obj(pt=ptlist[2], eta=etalist[2], phi=philist[2], mass=masslist[2])
        top2_vec = vector.obj(pt=ptlist[3], eta=etalist[3], phi=philist[3], mass=masslist[3])
        ttbar_vec = top1_vec + top2_vec
        ttbar_mass = ttbar_vec.mass
        rapidity_1 = math.atanh(top1_vec.pz/top1_vec.E)
        rapidity_2 = math.atanh(top2_vec.pz/top2_vec.E)
        delta_rapidity = rapidity_1 - rapidity_2

        if ttbar_mass < 400: ttbar_mass = 400
        if delta_rapidity > highest_delta_rapidity: delta_rapidity = highest_delta_rapidity
        if delta_rapidity < lowest_delta_rapidity:  delta_rapidity = lowest_delta_rapidity

        #print(ttbar_mass, delta_rapidity)
        #print(math.floor(ttbar_mass/10)*10, math.floor(delta_rapidity*100)/100)
        weight_entry = ttbar_hathor_df[(ttbar_hathor_df["m_tt"]==math.floor(ttbar_mass/10)*10) & (abs(ttbar_hathor_df["rapidity"] - math.floor(delta_rapidity*100)/100) < 0.001)]
        if len(weight_entry) == 0:
            weight_entry = ttbar_hathor_df[(abs(ttbar_hathor_df["rapidity"] - math.floor(delta_rapidity*100)/100) < 0.001)]
            if ttbar_mass < weight_entry["m_tt"].min(): ttbar_mass = weight_entry["m_tt"].min()
            if ttbar_mass > weight_entry["m_tt"].max(): ttbar_mass = weight_entry["m_tt"].max()
            #print("corrected as ", ttbar_mass, delta_rapidity)
            weight_entry = ttbar_hathor_df[(ttbar_hathor_df["m_tt"]==math.floor(ttbar_mass/10)*10) & (abs(ttbar_hathor_df["rapidity"] - math.floor(delta_rapidity*100)/100) < 0.001)]

        mother_id1 = pdgidlist[int(motherlist[2])]
        mother_id2 = pdgidlist[int(motherlist[3])]

        process_type = 0 # gg -> ttbar
        if abs(mother_id1) in [1, 3, 5] and abs(mother_id2) in [1, 3, 5]: process_type = 1 # dd -> ttbar
        if abs(mother_id1) in [2, 4, 6] and abs(mother_id2) in [2, 4, 6]: process_type = 2 # uu -> ttbar

        yt_key = {0: "K_gg_", 1: "K_dd_", 2: "K_uu_"}
        yt_fitting_values = np.array([1+weight_entry[yt_key[process_type]+f"{yt:.2f}"].iloc[0] for yt in np.arange(0, 4.1, 0.25)])
        #print(yt_fitting_values)
        yt_fitting_coeffs = np.polyfit(np.linspace(0, 4, 17), yt_fitting_values, 2)
        #print(yt_fitting_coeffs)
        yt_fitting_poly = np.poly1d(yt_fitting_coeffs)
        for yt in np.arange(0, 601, 50):
            fourtops_np[f"hathor_wyt_{yt}"].append(yt_fitting_poly(yt/172.5))
        fourtops_np["hathor_wyt_sm"].append(weight_entry[yt_key[process_type]+f"1.00"].iloc[0] + 1)

print("Constructing object collections")
jetcoll = fourtops_tree.arrays([f"selectedJets_{UNCVARIANT}_pt", f"selectedJets_{UNCVARIANT}_eta", \
                                 f"selectedJets_{UNCVARIANT}_phi", f"selectedJets_{UNCVARIANT}_mass"], library="np", how=list, cut=EVENT_CUT)
bjetcoll = fourtops_tree.arrays([f"selectedBJets_{UNCVARIANT}_pt", f"selectedBJets_{UNCVARIANT}_eta", \
                                 f"selectedBJets_{UNCVARIANT}_phi", f"selectedBJets_{UNCVARIANT}_mass"], library="np", how=list, cut=EVENT_CUT)
nonbjetcoll = fourtops_tree.arrays([f"selectedNonBJets_{UNCVARIANT}_pt",  f"selectedNonBJets_{UNCVARIANT}_eta", \
                                    f"selectedNonBJets_{UNCVARIANT}_phi", f"selectedNonBJets_{UNCVARIANT}_mass"], library="np", how=list, cut=EVENT_CUT)
muoncoll = fourtops_tree.arrays(["tightMuons_pt",  "tightMuons_eta", "tightMuons_phi", "tightMuons_mass", "tightMuons_charge"], \
                                library="np", how=list, cut=EVENT_CUT)
eleccoll = fourtops_tree.arrays(["tightElectrons_pt",  "tightElectrons_eta", "tightElectrons_phi", "tightElectrons_mass", "tightElectrons_charge"], \
                                library="np", how=list, cut=EVENT_CUT)

jetobjcoll = []
bjetobjcoll = []
nonbjetobjcoll = []
leptonobjcoll = []
lepton_p_objcoll = []
lepton_m_objcoll = []

for ptset, etaset, phiset, massset in zip(*jetcoll):
    jetobjcoll.append([vector.obj(pt=pt, eta=eta, phi=phi, mass=mass) for pt, eta, phi, mass in zip(ptset, etaset, phiset, massset)])
for ptset, etaset, phiset, massset in zip(*bjetcoll):
    bjetobjcoll.append([vector.obj(pt=pt, eta=eta, phi=phi, mass=mass) for pt, eta, phi, mass in zip(ptset, etaset, phiset, massset)])
for ptset, etaset, phiset, massset in zip(*nonbjetcoll):
    nonbjetobjcoll.append([vector.obj(pt=pt, eta=eta, phi=phi, mass=mass) for pt, eta, phi, mass in zip(ptset, etaset, phiset, massset)])
for e_ptset, e_etaset, e_phiset, e_massset, e_chargeset, m_ptset, m_etaset, m_phiset, m_massset, m_chargeset in zip(*eleccoll, *muoncoll):
    event = []
    lps = []
    lms = []
    for pt, eta, phi, mass, charge in zip(e_ptset, e_etaset, e_phiset, e_massset, e_chargeset): 
        electron_vec = vector.obj(pt=pt, eta=eta, phi=phi, mass=mass)
        electron_vec.charge = charge
        electron_vec.isMuon = 0
        event.append(electron_vec)
        if charge == 1: lps.append(electron_vec)
        else: lms.append(electron_vec)
    for pt, eta, phi, mass, charge in zip(m_ptset, m_etaset, m_phiset, m_massset, m_chargeset): 
        muon_vec = vector.obj(pt=pt, eta=eta, phi=phi, mass=mass)
        muon_vec.charge = charge
        muon_vec.isMuon = 0
        event.append(muon_vec)
        if charge == 1: lps.append(muon_vec)
        else: lms.append(muon_vec)
    event.sort(key=lambda x: x.pt, reverse=True)
    lps.sort(key=lambda x: x.pt, reverse=True)
    lms.sort(key=lambda x: x.pt, reverse=True)
    leptonobjcoll.append(event)
    lepton_p_objcoll.append(lps)
    lepton_m_objcoll.append(lms)
    
print("Retrieving fat jet invariant mass")

fatjetcoll = fourtops_tree.arrays([f"selectedFatJets_{UNCVARIANT}_pt", f"selectedFatJets_{UNCVARIANT}_mass", f"selectedFatJets_{UNCVARIANT}_deepTagMD_TvsQCD", f"selectedJets_{UNCVARIANT}_pt"], library="np", how=list, cut=EVENT_CUT)
fatjetmass = []
fatjetptrat = []
fatjetpt = []
nfatjets = []
for ptfats, massfats, tagfats, ptjets in np.transpose(np.array(fatjetcoll)):
    nfatjets.append(len(massfats))
    if len(massfats) == 0: 
        fatjetmass.append(-1)
        fatjetptrat.append(0)
        fatjetpt.append(0)
    else: 
        fatjetmass.append(massfats[np.argmax(tagfats)])
        fatjetptrat.append(ptfats[np.argmax(tagfats)]/sum(ptjets))
        fatjetpt.append(ptfats[0])

fourtops_pd["fatjetmass"] = fatjetmass
fourtops_pd["fatjetptrat"] = fatjetptrat
fourtops_pd["fatjetpt"] = fatjetpt
fourtops_pd["n_fatjets"] = nfatjets
    
print("Calculating lepton-related quantities")
lepton_pt = []
lepton_charge = []
lepton_isMu = []
isElEl = []
isElMu = []
isMuMu = []
for m, e, mch, ech in zip(fourtops_np["tightMuons_pt"], fourtops_np["tightElectrons_pt"], fourtops_np["tightMuons_charge"], fourtops_np["tightElectrons_charge"]):
    #lepton_pt.append(sorted(np.concatenate((e, m)), key=lambda x: -x))
    
    leptoncoll = []
    for pt, charge in zip(m, mch): leptoncoll.append((pt, charge, 1))
    for pt, charge in zip(e, ech): leptoncoll.append((pt, charge, 0))
    leptoncoll = sorted(leptoncoll, key=lambda x: -x[0])
    lepton_pt.append([pt for (pt, _, _) in leptoncoll])
    lepton_charge.append([charge for (_, charge, _) in leptoncoll])
    lepton_isMu.append([isMu for (_, _, isMu) in leptoncoll])
    
    isElEl.append(1 if len(e) == 2 else 0)
    isElMu.append(1 if (len(e) == 1) and (len(m) == 1) else 0)
    isMuMu.append(1 if len(m) == 2 else 0)
lepton_pt = np.array(lepton_pt)
lepton_charge = np.array(lepton_charge)
lepton_isMu = np.array(lepton_isMu)
fourtops_pd["isElEl"] = isElEl
fourtops_pd["isElMu"] = isElMu
fourtops_pd["isMuMu"] = isMuMu
fourtops_pd["FTALepton1_pt"] = lepton_pt[:, 0]
fourtops_pd["FTALepton2_pt"] = lepton_pt[:, 1]
fourtops_pd["FTALepton1_charge"] = lepton_charge[:, 0]
fourtops_pd["FTALepton2_charge"] = lepton_charge[:, 1]
fourtops_pd["FTALepton1_isMu"] = lepton_isMu[:, 0]
fourtops_pd["FTALepton2_isMu"] = lepton_isMu[:, 1]

lepton_dRll = []
lepton_dphi_ll = []
lepton_invmass = []
#for m_eta, m_phi, e_eta, e_phi in zip(fourtops_np["tightMuons_eta"], fourtops_np["tightMuons_phi"], \
#                                      fourtops_np["tightElectrons_eta"], fourtops_np["tightElectrons_phi"]):
#    l_eta = np.concatenate((m_eta, e_eta))
#    l_phi = np.concatenate((m_phi, e_phi))
#    lepton_dRll.append(np.sqrt((l_eta[0]-l_eta[1])**2 + min(abs(l_phi[0]-l_phi[1]), 2*np.pi-abs(l_phi[0]-l_phi[1]))**2))
#    lepton_dphi_ll.append(min(abs(l_phi[0]-l_phi[1]), 2*np.pi-abs(l_phi[0]-l_phi[1])))

for event_leptons in leptonobjcoll:
    lepton_dRll.append(event_leptons[0].deltaR(event_leptons[1]))
    lepton_dphi_ll.append(abs(event_leptons[0].deltaphi(event_leptons[1])))
    lepton_invmass.append((event_leptons[0]+event_leptons[1]).mass)
    
fourtops_pd["FTALepton_dRll"] = lepton_dRll
fourtops_pd["dphi_ll"] = lepton_dphi_ll
fourtops_pd["lepton_invmass"] = lepton_invmass

print("Calculating jet-related quantities")
jet_pt = []
jet_btag = []
jet_btag_btagsorted = []

for j in fourtops_np[f"selectedJets_{UNCVARIANT}_pt"]:
    jet_pt.append(j[:4])
jet_pt = np.array(jet_pt)
for i in range(4): fourtops_pd[f"FTAJet{i+1}_pt"] = jet_pt[:, i]

for b in fourtops_np[f"selectedJets_{UNCVARIANT}_btagDeepFlavB"]:
    jet_btag.append(b[:4])
jet_btag = np.array(jet_btag)
for i in range(4): fourtops_pd[f"FTAJet{i+1}_btag"] = jet_btag[:, i]

for j, b in zip(fourtops_np[f"selectedJets_{UNCVARIANT}_pt"], fourtops_np[f"selectedJets_{UNCVARIANT}_btagDeepFlavB"]):
    jet_btag_btagsorted.append(b[np.argsort(b)[::-1][:4]])
jet_btag_btagsorted = np.array(jet_btag_btagsorted)
for i in range(4): fourtops_pd[f"FTAJet{i+1}_btag_btagsorted"] = jet_btag_btagsorted[:, i]

fourtops_pd["nJets"]  = fourtops_np[f"nselectedJets_{UNCVARIANT}"]
fourtops_pd["nBJets"] = fourtops_np[f"nselectedBJets_{UNCVARIANT}"]

fourtops_pd["HTb"] = np.array([np.sum(jet) for jet in fourtops_np[f"selectedBJets_{UNCVARIANT}_pt"]])
fourtops_pd["HT_nom"] = np.array([np.sum(a) for a in fourtops_np[f"selectedJets_{UNCVARIANT}_pt"]])
fourtops_pd["HTRat_nom"] = np.array([np.sum(a[:4])/np.sum(a) for a in fourtops_np[f"selectedJets_{UNCVARIANT}_pt"]])
fourtops_pd["H_nom"] = np.array([np.sum(a*np.cosh(eta)) \
                                 for a, eta in zip(fourtops_np[f"selectedJets_{UNCVARIANT}_pt"], fourtops_np[f"selectedJets_{UNCVARIANT}_eta"])])
fourtops_pd["HTH_nom"] = fourtops_pd["HT_nom"]/fourtops_pd["H_nom"]

mass2j = {}
for j1, j2 in itertools.combinations(range(4), 2):
    mass2j[f"{j1+1}{j2+1}"] = []

for jets in jetobjcoll:
    for j1, j2 in itertools.combinations(range(4), 2):
        mass2j[f"{j1+1}{j2+1}"].append((jets[j1]+jets[j2]).mass)

for j1, j2 in itertools.combinations(range(4), 2):
    fourtops_pd[f"mass_j{j1+1}{j2+1}"] = mass2j[f"{j1+1}{j2+1}"]

#dRbb = []
#dphibb = []
#for eta, phi, btag in zip(fourtops_np["selectedJets_nominal_eta"], \
#                              fourtops_np["selectedJets_nominal_phi"], fourtops_np["selectedJets_nominal_btagDeepFlavB"]):
#    jetlist = []
#    for jeteta, jetphi, jetbtag in zip(eta, phi, btag):
#        jetlist.append((jeteta, jetphi, jetbtag))
#    jetlist.sort(key=lambda x: -x[-1])
#    jetlist = np.array(jetlist)
#    #dRbb.append(np.sqrt((jetlist[0, 0] - jetlist[1, 0])**2 + min(abs(jetlist[0, 1]-jetlist[1, 1]), 2*np.pi-abs(jetlist[0, 1]-jetlist[1, 1]))**2))
#    dphibb.append(min(abs(jetlist[0, 1]-jetlist[1, 1]), 2*np.pi-abs(jetlist[0, 1]-jetlist[1, 1])))
#fourtops_pd["dRbb_nom"] = dRbb
#fourtops_pd["dphibb"] = dphibb

fourtops_pd["MET_pt"] = fourtops_np["MET_pt"]

print("Calculating event shapes")

def isotropy_calc(objects, numSteps = 100):
    elist = []
    for phi in np.linspace(2*np.pi/numSteps, 2*np.pi, numSteps):
        objsum = 0
        for obj in objects: objsum += np.abs(np.cos(phi)*obj.pt*np.cos(obj.phi) + np.sin(phi)*obj.pt*np.sin(obj.phi))
        elist.append(objsum)
    elist.sort()
    eOut = elist[0]
    eIn  = elist[-1]
    return (eIn-eOut)/eIn

def circularity_calc(objects, numSteps = 100):
    area = sum([obj.pt for obj in objects])
    circularity = -1
    for phi in np.linspace(2*np.pi/numSteps, 2*np.pi, numSteps):
        objsum = 0
        for obj in objects: objsum += np.abs(np.cos(phi)*obj.pt*np.cos(obj.phi) + np.sin(phi)*obj.pt*np.sin(obj.phi))
        tmp = np.pi/2*objsum/area
        if (circularity < 0 or tmp < circularity): circularity = tmp
    return circularity

def eventshapes_calc(objects):
    sphericity_matrix = np.zeros([3, 3])
    sumP2 = 0
    for obj in objects:
        px = obj.pt*np.cos(obj.phi)
        py = obj.pt*np.sin(obj.phi)
        pz = obj.pt*np.sinh(obj.eta)
        sumP2 += (obj.pt*np.cosh(obj.eta))**2
        sphericity_matrix[0][0] += px**2
        sphericity_matrix[1][1] += py**2
        sphericity_matrix[2][2] += pz**2
        sphericity_matrix[0][1] += px*py
        sphericity_matrix[0][2] += px*pz
        sphericity_matrix[1][2] += py*pz
    sphericity_matrix[0][1] = sphericity_matrix[1][0]
    sphericity_matrix[0][2] = sphericity_matrix[2][0]
    sphericity_matrix[1][2] = sphericity_matrix[2][1]
    sphericity_matrix = sphericity_matrix/sumP2
    eigenvals, _ = np.linalg.eigh(sphericity_matrix)
    # Smallest first, starting with index 0
    eigenvals.sort()
    # sphericity, aplanarity, C, 
    sphericity = (eigenvals[0] + eigenvals[1])*3/2
    aplanarity = eigenvals[0]*3/2
    C = 3*(eigenvals[0]*eigenvals[1] + eigenvals[1]*eigenvals[2] + eigenvals[0]*eigenvals[2])
    D = 27*eigenvals[0]*eigenvals[1]*eigenvals[2]
    return sphericity, aplanarity, C, D

def alphaT_calc(objects):
    if len(objects) < 2: return -1
    sum_et = sum([obj.et for obj in objects])
    sum_px = sum([obj.pt*np.cos(obj.phi) for obj in objects])
    sum_py = sum([obj.pt*np.sin(obj.phi) for obj in objects])
    
    delta_sum_et = []
    for obj1, obj2 in itertools.combinations(objects, 2):
        delta_sum_et.append(abs(obj1.et - obj2.et))
    min_delta_sum_et = min(delta_sum_et)
    result = 0.5*(sum_et - min_delta_sum_et)/np.sqrt(sum_et*sum_et - (sum_px*sum_px + sum_py*sum_py))
    return result

isotropy = []
circularity = []
sphericity = []
aplanarity = []
shapeC = []
shapeD = []
alphaT = []

for pt, eta, phi, mass, njets in tqdm.tqdm(zip(fourtops_np[f"selectedJets_{UNCVARIANT}_pt"], fourtops_np[f"selectedJets_{UNCVARIANT}_eta"], \
                                               fourtops_np[f"selectedJets_{UNCVARIANT}_phi"], fourtops_np[f"selectedJets_{UNCVARIANT}_mass"], \
                                               fourtops_np[f"nselectedJets_{UNCVARIANT}"]), total=len(fourtops_np[f"nselectedJets_{UNCVARIANT}"])):
    sphericity_matrix = np.zeros([3, 3])
    sumP2 = 0
    iso  = isotropy_calc([vector.obj(pt=pt[i], eta=eta[i], phi=phi[i], mass=mass[i]) for i in range(njets)])
    circ = circularity_calc([vector.obj(pt=pt[i], eta=eta[i], phi=phi[i], mass=mass[i]) for i in range(njets)])
    s, apl, shapec_event, shaped_event = eventshapes_calc([vector.obj(pt=pt[i], eta=eta[i], phi=phi[i], mass=mass[i]) for i in range(njets)])
    alpT = alphaT_calc([vector.obj(pt=pt[i], eta=eta[i], phi=phi[i], mass=mass[i]) for i in range(njets)])
    isotropy.append(iso)
    circularity.append(circ)
    sphericity.append(s)
    aplanarity.append(apl)
    shapeC.append(shapec_event)
    shapeD.append(shaped_event)
    alphaT.append(alpT)
    
fourtops_pd["isotropy"] = isotropy
fourtops_pd["circularity"] = circularity
fourtops_pd["sphericity"] = sphericity
fourtops_pd["aplanarity"] = aplanarity
fourtops_pd["shapeC"] = shapeC
fourtops_pd["shapeD"] = shapeD
fourtops_pd["alphaT"] = alphaT

isotropy_mbblljj = []
circularity_mbblljj = []
sphericity_mbblljj = []
aplanarity_mbblljj = []
shapeC_mbblljj = []
shapeD_mbblljj = []
alphaT_mbblljj = []

for event_bjets, event_nonbjets, event_leptons in tqdm.tqdm(zip(bjetobjcoll, nonbjetobjcoll, leptonobjcoll), total=len(bjetobjcoll)):
    iso = isotropy_calc(event_bjets[:2] + event_leptons[:2] + event_nonbjets[:2])
    circ = circularity_calc(event_bjets[:2] + event_leptons[:2] + event_nonbjets[:2])
    s, apl, shapec_event, shaped_event = eventshapes_calc(event_bjets[:2] + event_leptons[:2] + event_nonbjets[:2])
    alpT = alphaT_calc(event_bjets[:2] + event_leptons[:2] + event_nonbjets[:2])
    
    isotropy_mbblljj.append(iso)
    circularity_mbblljj.append(circ)
    sphericity_mbblljj.append(s)
    aplanarity_mbblljj.append(apl)
    shapeC_mbblljj.append(shapec_event)
    shapeD_mbblljj.append(shaped_event)
    alphaT_mbblljj.append(alpT)
    
fourtops_pd["isotropy_mbblljj"] = isotropy_mbblljj
fourtops_pd["circularity_mbblljj"] = circularity_mbblljj
fourtops_pd["sphericity_mbblljj"] = sphericity_mbblljj
fourtops_pd["aplanarity_mbblljj"] = aplanarity_mbblljj
fourtops_pd["shapeC_mbblljj"] = shapeC_mbblljj
fourtops_pd["shapeD_mbblljj"] = shapeD_mbblljj
fourtops_pd["alphaT_mbblljj"] = alphaT_mbblljj

print("Calculating dRjet, dphijet, and dRbb")
dRjet = {}
dphijet = {}
dRbb = []
dphibb = []

for i, j in list(itertools.combinations(range(4), 2)):
    dRjet[f"dRjet{i+1}{j+1}"] = []
    dphijet[f"dphijet{i+1}{j+1}"] = []

for pt, eta, phi in tqdm.tqdm(zip(fourtops_np[f"selectedJets_{UNCVARIANT}_pt"], fourtops_np[f"selectedJets_{UNCVARIANT}_eta"], \
                                  fourtops_np[f"selectedJets_{UNCVARIANT}_phi"]), total=len(fourtops_np[f"selectedJets_{UNCVARIANT}_pt"])):
    for i, j in list(itertools.combinations(range(4), 2)):
        dphijet[f"dphijet{i+1}{j+1}"].append(
            abs(vector.obj(pt=pt[i], eta=eta[i], phi=phi[i]).deltaphi(vector.obj(pt=pt[j], eta=eta[j], phi=phi[j])))
        )
        dRjet[f"dRjet{i+1}{j+1}"].append(vector.obj(pt=pt[i], eta=eta[i], phi=phi[i]).deltaR(vector.obj(pt=pt[j], eta=eta[j], phi=phi[j])))
for pt, eta, phi in zip(fourtops_np[f"selectedBJets_{UNCVARIANT}_pt"], fourtops_np[f"selectedBJets_{UNCVARIANT}_eta"], \
                        fourtops_np[f"selectedBJets_{UNCVARIANT}_phi"]):
    dRbb.append(vector.obj(pt=pt[0], eta=eta[0], phi=phi[0]).deltaR(vector.obj(pt=pt[1], eta=eta[1], phi=phi[1])))
    dphibb.append(abs(vector.obj(pt=pt[0], eta=eta[0], phi=phi[0]).deltaphi(vector.obj(pt=pt[1], eta=eta[1], phi=phi[1]))))
    
for i, j in list(itertools.combinations(range(4), 2)):
    fourtops_pd[f"dRjet{i+1}{j+1}"] = dRjet[f"dRjet{i+1}{j+1}"]
    fourtops_pd[f"dphijet{i+1}{j+1}"] = dphijet[f"dphijet{i+1}{j+1}"]
fourtops_pd["dRbb"] = dRbb
fourtops_pd["dphibb"] = dphibb

print("Calculating dR_blbl and mass_blbl")
fourtops_np["deltaR_bl1"] = []
fourtops_np["deltaR_bl2"] = []
fourtops_np["deltaR_blp"] = []
fourtops_np["deltaR_blm"] = []
fourtops_np["m_bl1"] = []
fourtops_np["m_bl2"] = []
fourtops_np["deltaR_blbl"] = []
fourtops_np["m_blbl"] = []
fourtops_np["dRll"] = []
fourtops_np["m_bblljj"] = []
fourtops_np["m_bb4j"] = []

#for b_pt, b_eta, b_phi, b_mass, e_pt, e_eta, e_phi, e_mass, mu_pt, mu_eta, mu_phi, mu_mass \
#in tqdm.tqdm(zip(fourtops_np["selectedBJets_nominal_pt"], fourtops_np["selectedBJets_nominal_eta"], \
#       fourtops_np["selectedBJets_nominal_phi"], fourtops_np["selectedBJets_nominal_mass"], \
#       fourtops_np["tightElectrons_pt"],  fourtops_np["tightElectrons_eta"], \
#       fourtops_np["tightElectrons_phi"], fourtops_np["tightElectrons_mass"], \
#       fourtops_np["tightMuons_pt"],  fourtops_np["tightMuons_eta"], \
#       fourtops_np["tightMuons_phi"], fourtops_np["tightMuons_mass"], \
#      )):
    
for vec_blist, vec_llist in tqdm.tqdm(zip(bjetobjcoll, leptonobjcoll), total=len(bjetobjcoll)):
    #vec_blist = [vector.obj(pt=b_pt[i], eta=b_eta[i], phi=b_phi[i], mass=b_mass[i]) for i in range(len(b_pt))]
    #vec_llist = []
    
    #for pt, eta, phi, mass in zip(e_pt, e_eta, e_phi, e_mass): vec_llist.append(vector.obj(pt=pt, eta=eta, phi=phi, mass=mass))
    #for pt, eta, phi, mass in zip(mu_pt, mu_eta, mu_phi, mu_mass): vec_llist.append(vector.obj(pt=pt, eta=eta, phi=phi, mass=mass))
    
    vec_blpairs = []
    
    b_choices = list(range(len(vec_blist)))
    l_choices = list(range(len(vec_llist)))
    
    while len(vec_blpairs) != 2:
        allpairs = []
        for l_index in l_choices:
            for b_index in b_choices:
                allpairs.append((l_index, b_index, vec_blist[b_index].deltaR(vec_llist[l_index])))
        allpairs.sort(key=lambda x: x[-1])
        vec_blpairs.append((allpairs[0][1], allpairs[0][0]))
        l_choices.remove(l_index)
        b_choices.remove(b_index)
    
    #for b0, b1 in itertools.combinations(range(len(vec_blist)), 2):
    #    vec_blpairs.append([(b0, 0, b1, 1), (vec_blist[b0].deltaR(vec_llist[0]), vec_blist[b1].deltaR(vec_llist[1]))])
    #    vec_blpairs.append([(b0, 1, b1, 0), (vec_blist[b0].deltaR(vec_llist[1]), vec_blist[b1].deltaR(vec_llist[0]))])
        
    #best_dRblbl = max(min(vec_blpairs, key=lambda x: max(x[-1]))[1])
    #possible_dRblbl = [blpair for blpair in vec_blpairs if max(blpair[-1])==best_dRblbl]
    #best_b0, best_l0, best_b1, best_l1 = min(possible_dRblbl, key=lambda x: min(x[-1]))[0]
    #vec_blpair = [vec_blist[best_b0] + vec_llist[best_l0], vec_blist[best_b1] + vec_llist[best_l1]]

    vec_blpairs.sort(key=lambda x: x[-1])
    best_b0 = vec_blpairs[0][0]
    best_b1 = vec_blpairs[1][0]
    best_b_list = [vec_blpairs[i][0] for i in range(len(vec_llist))]
    
    fourtops_np["deltaR_bl1"].append(vec_blist[best_b_list[0]].deltaR(vec_llist[0]))
    fourtops_np["deltaR_bl2"].append(vec_blist[best_b_list[1]].deltaR(vec_llist[1]))
    fourtops_np["m_bl1"].append((vec_blist[best_b_list[0]]+vec_llist[0]).mass)
    fourtops_np["m_bl2"].append((vec_blist[best_b_list[1]]+vec_llist[1]).mass)

    fourtops_np["deltaR_blbl"].append((vec_blist[best_b_list[0]]+vec_llist[0]).deltaR(vec_blist[best_b_list[1]]+vec_llist[1]))
    fourtops_np["m_blbl"].append((vec_blist[best_b_list[0]]+vec_blist[best_b_list[1]]+vec_llist[0]+vec_llist[1]).mass)
    
    if vec_llist[0].charge * vec_llist[1].charge == 1:
        fourtops_np["deltaR_blp"].append(-1)
        fourtops_np["deltaR_blm"].append(-1)
    else:
        for l_index in range(len(vec_llist)):
            if vec_llist[l_index].charge == 1: fourtops_np["deltaR_blp"].append(vec_blist[best_b_list[l_index]].deltaR(vec_llist[l_index]))
            elif vec_llist[l_index].charge == -1: fourtops_np["deltaR_blm"].append(vec_blist[best_b_list[l_index]].deltaR(vec_llist[l_index]))
    
#for vec_blist, vec_lplist, vec_lmlist in tqdm.tqdm(zip(bjetobjcoll, lepton_p_objcoll, lepton_m_objcoll), total=len(bjetobjcoll)):
#    if len(vec_lplist) != 1 or len(vec_lmlist) != 1:
#        fourtops_np["deltaR_blp"].append(-1)
#        fourtops_np["deltaR_blm"].append(-1)
#    else:
#        vec_blpairs = []
#        
#        for b0, b1 in itertools.permutations(range(len(vec_blist)), 2):
#            vec_blpairs.append((b0, b1, (vec_blist[b0].deltaR(vec_lplist[0]), vec_blist[b1].deltaR(vec_lmlist[0]))))
#
#        best_dRblbl = max(min(vec_blpairs, key=lambda x: max(x[-1]))[-1])
#        possible_dRblbl = [blpair for blpair in vec_blpairs if max(blpair[-1])==best_dRblbl]
#        best_b0, best_b1, _ = min(possible_dRblbl, key=lambda x: min(x[-1]))
#        fourtops_np["deltaR_blp"].append(vec_blist[best_b0].deltaR(vec_lplist[0]))
#        fourtops_np["deltaR_blm"].append(vec_blist[best_b0].deltaR(vec_lmlist[0]))

for vec_blist, vec_llist, vec_nonblist in tqdm.tqdm(zip(bjetobjcoll, leptonobjcoll, nonbjetobjcoll), total=len(nonbjetobjcoll)):
    vec_bblljj = vec_blist[0] + vec_blist[1] + vec_llist[0] + vec_llist[1]
    if len(vec_nonblist) > 0: vec_bblljj += vec_nonblist[0]
    if len(vec_nonblist) > 1: vec_bblljj += vec_nonblist[1]
    fourtops_np["m_bblljj"].append(vec_bblljj.mass)
    vec_bb4j = vec_blist[0] + vec_blist[1]
    for i in range(min(len(vec_nonblist), 4)): vec_bb4j += vec_nonblist[i]
    fourtops_np["m_bb4j"].append(vec_bb4j.mass)
    
for key in ["deltaR_bl1", "deltaR_bl2", "deltaR_blm", "deltaR_blp", "m_bl1", "m_bl2", "deltaR_blbl", "m_blbl", "m_bblljj", "m_bb4j"]: 
    print(f"Filling {key}")
    fourtops_pd[key] = fourtops_np[key]
    
print("Copying y_t weights")
fourtops_pd["weights_yt_sm"] = fourtops_np["weights_yt_sm"]
for yt in range(0, 601, 50):
    fourtops_pd[f"weights_yt_{yt}"] = fourtops_np[f"weights_yt_{yt}"]

if args.ttbar_weight:
    for yt in np.arange(0, 601, 50):
        fourtops_pd[f"hathor_wyt_{yt}"] = fourtops_np[f"hathor_wyt_{yt}"]
    fourtops_pd["hathor_wyt_sm"] = fourtops_np[f"hathor_wyt_sm"]

if UNCVARIANT == "nominal":
    print("Copying muRF and ISR/FSR weights")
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
    for weight in muRF_and_radiation_weights:
        fourtops_pd[weight] = fourtops_np[weight]

print("Saving")
#outfilename = '.'.join(args.filename.split('.')[:-1]) + ".csv"
outfilename = args.outfilename
fourtops_pd.to_csv(outfilename, index=False)
print("Done")