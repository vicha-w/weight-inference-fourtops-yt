WORKSPACE=$1
LUMI=$2

source /work/home/vwachira/CMSSW_14_1_0_pre5/src/cmsset_default.sh
eval `scramv1 runtime -sh`

lumiscale=$(echo "$LUMI / 49.81" | bc -l)
lumiscale_pretty=$(printf "%.02f" $lumiscale)
echo "Starting fitting with lumiscale =" $lumiscale_pretty

combine -M FitDiagnostics $WORKSPACE --freezeParameters r,ttbar_reduction_rate,lumiscale,bt -n _yt_CP_even_inclusive_${LUMI} -t -1 --setParameters yt=1,bt=0,r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt

combine -M MultiDimFit $WORKSPACE --algo grid --points 351 --setParameterRanges yt=0,3.5 --alignEdges 1 --setParameters yt=1,bt=0,r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt --freezeParameters r,ttbar_reduction_rate,lumiscale,bt -n _yt_CP_even_scan_inclusive_${LUMI} -t -1

combine -M FitDiagnostics $WORKSPACE --freezeParameters r,ttbar_reduction_rate,lumiscale -n _yt_vs_bt_inclusive_${LUMI} -t -1 --setParameters yt=1,bt=0,r=1,ttbar_reduction_rate=1,lumiscale=$lumiscale --redefineSignalPOIs yt,bt

combine -M MultiDimFit $WORKSPACE --algo grid --points 5041 --setParameterRanges yt=0,3.5:bt=0,3.5 --alignEdges 1 --setParameters yt=1,bt=0,r=1,ttbar_reduction_rate=1,lumiscale=${lumiscale} --redefineSignalPOIs yt,bt -t -1 --freezeParameters r,ttbar_reduction_rate,lumiscale -n _yt_vs_yttth_scan_inclusive_${LUMI}