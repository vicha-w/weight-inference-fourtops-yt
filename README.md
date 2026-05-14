# weight-inference-fourtops-yt

## Requirements
- Python 3 with the following libraries:
    - pyROOT (may require ROOT installation)
    - uproot
    - Keras
    - matplotlib
    - mplhep
    - numpy
    - pandas
    - statsmodels
    - tensorflow
    - tqdm
    - vector
- GCC for compiling several generator tools
- Access to CMSSW installation on your machine. The generator chain will require several versions of CMSSW to generate specific steps within the chain. Refer to `cmssw_pipeline.sh` for more details.

## Steps overview
1. **Generate the data via the generator chain.** Based on our setup and generator scripts, the output should be in the form of a ROOT file. First the Les Houches Event (LHE) file must be generated, then the LHE file must be added into the chain of CMSSW setups to generate the final ROOT file in the nanoAOD format, suitable for the data preparation with nanoAOD-tools.
2. **Condense the data using nanoAODTools.** Once the ROOT file from the generator chain is ready, the ROOT file should then be further condensed into a smaller file format containing only necessary features of each collision event. This can be done using the set of scripts in `data_prep` directory.
3. **Train the model.** Scripts for training of both background rejection network and parameter inference network are available in `training` directory.
4. **Infer the variable value.** Model output is required for the inference of our parameter of interest. The directory `inference` should contain all the necessary scripts to calculate the model output as well as prepare the datacard input for Higgs Combine. Since Higgs Combine also requires another version of CMSSW, we have included the setup script for it as well.

## Installing CMSSW
_Under construction. In the meantime, please refer to your cluster administrator on how to access CMSSW there._

## Generator chain
1. Set up the generators necessary using `generator/setup_generator.sh` The script will set up MadGraph5, LHAPDF, POWHEG_BOX_V2, and CMSSW, as well as compiling LHAPDF and POWHEG_BOX_V2.
2. Run `generator/generate_mc_tttt.sh` to generate four top quark production MC samples in Les Houches Event file (LHE). The output of this script should be located in the directory `tttt_lhe`.

    This script will write necessary input files to generate the samples using MadGraph, and has the default value of $y_t$ set to `400`. To generate the four top quark samples with different values of $y_t$, such as the SM value of 172.5, adjust the value within the script containing the line
    ```bash
    echo "set yukawa 6 400" >> tttt_process_yt_launch.dat # adjust the y_t value here
    ```

    **IMPORTANT: You must keep track of the number of raw events generated for each sample in this step for normalisation purposes during the inference steps.**

3. Run `generator/generate_mc_bg.sh` to generate background MC samples in LHE file format. The background samples generated with this script are one ttbar sample and two ttH samples, all located in the directory `bg_lhe`. One ttH sample is for inference, named `bg_lhe/ttH_yt_inference.lhe`, while the other ttH sample is for training purposes only, named `bg_lhe/ttH_yt_training.lhe`.
4. Since LHC is (mainly) a proton-proton collider, there is a chance that more than one pair of protons will collide. This phenomenon is called _pileup_ and requires a separate simulation to add realistic noises to the main simulation. Run the script `generator/cmssw_pipeline_pileuppremix.sh` to generate pileup simulations. By default, the script should give 8 output files to the directory `pileup`, but you can modify the script to run multiple times and produce more pileup simulations.
5. For each LHE file generated, use `generator/cmssw_pipeline.sh` or `generator/cmssw_pipeline_genfilter.sh` to run the remaining steps in the simulation chain. 

    The script `generator/cmssw_pipeline_genfilter.sh` contains the generator-level filters that will filter only events with HT > 500 and 7+ generator-level particle jets. This script should be run with the LHE event file geerated from ttbar background to apply these generator-level filters for statistics purposes. _The other samples, which are ttH and four top quark production, should be processed using `generator/cmssw_pipeline.sh` which does not contain the genereator-level filters._

    You will also require to manually specify the paths to pileup simulation files made in step 4. See both scripts for more information.

    The output from this script will be in ROOT file format, located inside the newly-created directory `nanoaod_output`.

    **IMPORTANT: As with four top quark samples, you must also keep track of the number of raw events generated for each sample in this step.**

## Calculate ttbar electroweak correction weights
In this work, ttbar electroweak correction weights with respect to $y_t$ are also required, which can be calculated with HATHOR. The setup for HATHOR and a C++ program calculating such weights using the library provided by HATHOR is already set up.

The program can be executed via `generator/run_hathor.sh` script, and it should give the output file `yukawa_ttbar_corrections.csv` as a cleaned output. Unfortunately the output of the C++ program itself, compiled with HATHOR library with the aid of LHAPDF library, requires further cleaning, which the shell script will automatically handle.

## Data preparation with nanoAODTools
0. Start with a clean shell without any Python and GCC imports to avoid conflicts with CMSSW versions of both programs.
1. Set up necessary nanoAOD and CMSSW using `data_prep/setup_nanoaod.sh` script.
2. Navigate to `CMSSW_11_1_6/src` and invoke `cmsenv` to set up CMSSW binaries.
3. Using the ROOT output file from CMSSW pipeline script, run the nanoAOD processor with

    ```bash
    python PhysicsTools/NanoAODTools/processors/ttX3.py -i ROOT_FILE --year 2017 OUTPUT
    ```
    where `ROOT_FILE` represents the input ROOT file and `OUTPUT` represents the output _directory_ where the output will be stored. The flag `--year 2017` is required since we are preparing the samples usign 2017 configuration of CMS detector.

    The output of this script is a smaller ROOT file in the ntuple format, named `$(basename ROOT_FILE .root)_Friend.root`, containing only necessary sets of variables. However, we will skim this file further.
4. Start a new clean shell to avoid conflicts with Python modules and packages in CMSSW.
5. With the output ROOT file obtained in step 3, run the Python script `data_prep/variables_extract.py` with the arguments

    ```bash
    python data_prep/variables_extract.py INPUT_ROOT_FILE OUTPUT_CSV_FILE [--ttbar-weight] [--unc-variant]
    ```

    The script accepts the input ROOT file in the ntuple format and writes a CSV file containing necessary variables for the training and inference steps.

    If the input ROOT file is generated with ttbar process, the option `--ttbar-weight` is required to add electroweak correction weights calculated from HATHOR. **In this case, the script will also require the CSV file containing ttbar electroweak correction weights. The file path should be specified in `HATHOR_WEIGHT_PATH` variable.**

    For inference, the uncertainty variants may be required. Valid options are `nominal`, `jesTotalUp`, `jesTotalDown`, `jerUp`, and `jerDown`. The default option is `nominal`.

## Model training
Two scripts for model training are provided: 
- `training/background_rejection_train.py` trains the background rejection network, which requires the event samples _in CSV format_ from four top quark, ttbar, and ttH production. File paths for the CSV files should be adjusted in the script and imported as Pandas DataFrames.
- `training/parameter_inference_train.py` trains the parameter inference network, which requires four top quark production samples _in CSV format_ with weights assigned. File paths for the CSV files should be adjusted accordingly.

## Inference
0. Parameter inference requires [Higgs Combine](https://cms-analysis.github.io/HiggsAnalysis-CombinedLimit/latest/). The script `inference/setup_higgs_combine.sh` can help you set them up. **Note that Higgs Combine requires CMSSW to be set up on your machine.**

    We also recommend you to have a look at the Higgs Combine documentation.
1. The outputs from both models are required for the parameter inference. This can be done with the script `inference/calculate_model_outputs.py` using the arguments
    ```bash
    python calculate_model_outputs.py INPUT_FILE OUTPUT_FILE [--ttbar] \
    [--ytmodel PARAMETER_INFERENCE_MODEL_PATH] \
    [--classifier BACKGROUND_REJECTION_MODEL_PATH]
    ```
2. Once the model outputs are calculated, the CSV files containing the final variables as well as the model outputs will be populated into histograms using the scripts `inference/datacard_construct.py` and `inference/datacard_construct_separatebins.py`. The first script will generate the event count histograms necessary for parameter inference, while the second script will separate the histogram bins and calculate the fitting polynomials for events yields of four top quark and ttbar production with respect to $y_t$.

    The first script, `inference/datacard_construct.py`, requires the CSV output file from step 1 with all the necessary model outputs. To use this script,
    ```bash
    python inference/datacard_construct.py INPUTDIR OUTPUTDIR
    ```
    Note that this script requires all files with different uncertainty variants generated from `data_prep/variables_extract.py` script, e.g. `nominal`, `jesTotalUp`, `jesTotalDown`, `jerUp`, and `jerDown`. The files should be stored in `OUTPUTDIR/[fourtops,ttbar,ttH]/*_{unc}.csv`, where `unc` is either `nominal`, `jesTotalUp`, `jesTotalDown`, `jerUp`, and `jerDown`. _Paths for this file can be adjusted in the code, with the goal of importing the corresponding CSV files with correct uncertainties into Pandas DataFrame._

    The output from the first script will be saved in the `OUTPUTDIR` directory. Most importantly, the ROOT file `OUTPUTDIR/inclusive_49.81.root` contains the populated histograms necessary for the second script, `inference/datacard_construct_separatebins.py`, which accepts the output from the first script as
    ```bash
    python inference/datacard_construct_separatebins.py OUTPUTDIR/inclusive_49.81.root SEPARATED_DATACARD_OUTPUT_DIR
    ```
    where `OUTPUTDIR/inclusive_49.81.root` is the output ROOT file from the first script. The output directory, `SEPARATED_DATACARD_OUTPUT_DIR`, contains all analysis inputs for Higgs Combine, separated by each histogram bin per file.
3. Once the input files for Higgs Combine is ready, they need to be combined into one datacard for the convenience of parameter inference. This can be done by using the scripts provided by Higgs Combine itself. To do this, navigate to the directory with the separated datacards _using a shell initialised with CMSSW version containing Higgs Combine_, and run the following:

    ```bash
    combineCards.py datacard_49.81_*_bin_*.txt > datacard_49.81_inclusive.txt
    echo "ttHrate rateParam * ttH @0^2 yt" >> datacard_49.81_inclusive.txt
    echo "lumiscale rateParam * * 1.0" >> datacard_49.81_inclusive.txt
    echo "nuisance edit freeze lumiscale" >> datacard_49.81_inclusive.txt
    text2workspace.py datacard_49.81_inclusive.txt \
        -o workspace_49.81_inclusive.root
    ```

    The above script will generate the combined datacard `datacard_49.81_inclusive.txt` and the Higgs Combine workspace file `workspace_49.81_inclusive.root`, which can be used for the final inference with Higgs Combine.
4. To calculate the best fit of $y_t$, use the script `inference/simple_breakdown_yt.sh` with the following arguments:
    ```bash
    sh inference/simple_breakdown_yt.sh WORKSPACE_FILE LUMI
    ```
    where `WORKSPACEFILE` is the path to the workspace file that is the output from step 3 (`workspace_49.81_inclusive.root`) and `LUMI` is the integrated luminosity value in inverse femtobarns _(49.81 for 2017 CMS, 138 for 2016--2018 CMS, and 3000 for HL-LHC settings)_.

    One of the output files, `breakdown_inclusive_LUMI.png`, shows the overall fitting of the parameter $y_t$, with the breakdown for impacts of systematic and statistical uncertainties, calculated at the luminosity amount of `LUMI`.

    For further information about the outputs, please consult the [Higgs combine documentation](https://cms-analysis.github.io/HiggsAnalysis-CombinedLimit/latest/).
5. To calculate the best fit of signal strength `r` (which is linked to the cross section quantity by $\sigma = r \times 14.6$ fb), remove the line starting with `tttt_norm` from the combined datacard `datacard_49.81_inclusive.txt` generated in step 3. You may use the following `sed` command:
    ```bash
    sed -e "/tttt_norm.*/d" datacard_49.81_inclusive.txt > datacard_49.81_inclusive_xsect.txt
    ```
    This removes the normalisation uncertainty of four top quark production from the fit. We will call this modified datacard `datacard_49.81_inclusive_xsect.txt`

    The workspace file for this datacard can be made the same way with
    ```
    text2workspace.py DATACARD -o WORKSPACE
    ```
    where `DATACARD` is the path to the datacard file, and `WORKSPACE` is the output name for the workspace file.

    Once the workspace file is created, use the script `inference/simple_breakdown_xsect.sh` with the same arguments in step 4. The output file, `breakdown_mu_inclusive_LUMI.png`, shows the overall fitting of the signal strength `r` in the same way as the $y_t$ fitting performed in step 4.

6. To perform the fit of two CP-violation parameters simultaneously, add the following lines at the end of a copy of the file `datacard_49.81_inclusive.txt`:

    ```
    bt param 1. 1. [0,3.5]
    ttttrate_CP rateParam * tttt (7.724-1.164*@0^2+2.434*@1^2+0.910*@0^4+2.183*@0^2*@1^2+1.424*@1^4)/(7.724-1.164*@0^2+0.910*@0^4) yt,bt
    ```

    The lines above introduce a new parameter, `bt`, in addition to `yt`, with the possible range of $[0, 3.5]$, as well as the four top quark production scaling factor with CP-violation case (Q. H. Cao et al., Phys. Rev. D 99 (11) 2019). If `bt` becomes zero, the scaling factor above should reduce to 1. We will refer to the modified datacard this way as `datacard_49.81_inclusive_CP.txt`

    Once the datacard is modified, generate the workspace file using the command
    ```bash
    text2workspace.py DATACARD -o WORKSPACE
    ```

    However, since this is a two-dimensional fitting involving two parameters, a different set of Higgs Combine commands is required. The commands are available in `inference/fitting_cp_2d.sh` and the script can be used in the same way as before. The main output for this file should be named as `higgsCombine_yt_vs_yttth_scan_inclusive_LUMI.MultiDimFit.mH120.root`, which contains the scan of negative log-likelihood values over the regions of both parameters.
    
    To plot the parameter fitting regions, use the Python script `inference/plot_2d_nll.py` with the syntax
    ```bash
    python plot_2d_nll.py FILENAME LUMI
    ```
    where `FILENAME` is the main output file from `inference/fitting_cp_2d.sh`, and `LUMI` is the integrated luminosity value.

    To remove the parametrisation of $y_t$ over ttbar and ttH production yields and introduce a freely-floating normalisation over ttH production, we need to remove them from `datacard_49.81_inclusive_CP.txt`. The bash script below should do exactly that.

    ```bash
    sed "/rateParam.*ttbar/d" datacard_49.81_inclusive_CP.txt > datacard_49.81_inclusive_CP_ttH_ttbar_not_parametrised.txt
    sed "/ttHrate/d" datacard_49.81_inclusive_CP_ttH_ttbar_not_parametrised.txt
    echo "ttHrate_freeparam param 1. 1. [0, 20.]" >> datacard_49.81_inclusive_CP_ttH_ttbar_not_parametrised.txt
    echo "ttHrate rateParam * ttH @0 ttHrate_freeparam" >> datacard_49.81_inclusive_CP_ttH_ttbar_not_parametrised.txt
    ```