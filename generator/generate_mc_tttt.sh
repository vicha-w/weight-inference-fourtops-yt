#!/bin/bash
#
# This script generates LHE files for tttt process
# with weights with respect to top Yukawa couplings.
# It should output the LHE file in
# $(pwd)/tttt_lhe

export STARTDIR=$(pwd)
source LHAPDF/setup_lhapdf.sh
mkdir tttt_lhe

export mg5_bin=MG5_aMC_v3_7_0/bin/mg5_aMC

echo "import sm-no_b_mass" > tttt_process_yt.dat
echo "generate p p > t t~ t t~ QED <= 2" >> tttt_process_yt.dat
echo "output tttt_process_yt" >> tttt_process_yt.dat

./$mg5_bin tttt_process_yt.dat

echo "change mode LO" >> tttt_process_yt/Cards/reweight_card.dat

echo "launch --rwgt_name=yt_SM" >> tttt_process_yt/Cards/reweight_card.dat
echo "   set yukawa 6 172.5" >> tttt_process_yt/Cards/reweight_card.dat

for yt in $(seq 0 50 600)
do
	echo "launch --rwgt_name=yt_${yt}" >> tttt_process_yt/Cards/reweight_card.dat
	echo "   set yukawa 6 ${yt}" >> tttt_process_yt/Cards/reweight_card.dat
done

sed -i -e "s/.*systematics_arguments.*/  ['--start_id=1001', '--mur=1,2,0.5', '--muf=1,2,0.5', '--together=muf,mur,dyn', '--dyn=-1,1,2,3,4', '--alps=0.5,1,2'] = systematics_arguments/g" tttt_process_yt/Cards/run_card.dat

echo "launch tttt_process_yt --name=pilotrun" > tttt_process_yt_launch.dat
echo "madspin=ON" >> tttt_process_yt_launch.dat
echo "set nevents 10000" >> tttt_process_yt_launch.dat
echo "set mass 6 172.5" >> tttt_process_yt_launch.dat
echo "set yukawa 6 400" >> tttt_process_yt_launch.dat
echo "set ebeam1 6500" >> tttt_process_yt_launch.dat
echo "set ebeam2 6500" >> tttt_process_yt_launch.dat
echo "set pdlabel lhapdf" >> tttt_process_yt_launch.dat
echo "set lhaid 325300" >> tttt_process_yt_launch.dat

./$mg5_bin tttt_process_yt_launch.dat
mv tttt_process_yt/Events/pilotrun/unweighted_events.lhe.gz $STARTDIR/tttt_lhe/tttt_events.lhe.gz
cd $STARTDIR/tttt_lhe/
tar xzv tttt_events.lhe.gz
cd ../..