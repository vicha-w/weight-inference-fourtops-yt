#!/bin/bash
#
# This script generates LHE files for ttbar and ttH backgrounds
# and should output _three_ LHE files at
# $(pwd)/bg_lhe

# ttH_yt_training.lhe is the ttH sample used for training only
# and should not be used for parameter inference.

write_reweighting_file()
{
cat > pwg-rwl.dat << EOF
<initrwgt>
<weightgroup name='scale_variation' combine='envelope' >
<weight id='1001'> lhapdf=325300 renscfact=1d0 facscfact=1d0 </weight>
<weight id='1002'> lhapdf=325300 renscfact=1d0 facscfact=2d0 </weight>
<weight id='1003'> lhapdf=325300 renscfact=1d0 facscfact=0.5d0 </weight>
<weight id='1004'> lhapdf=325300 renscfact=2d0 facscfact=1d0 </weight>
<weight id='1005'> lhapdf=325300 renscfact=2d0 facscfact=2d0 </weight>
<weight id='1006'> lhapdf=325300 renscfact=2d0 facscfact=0.5d0 </weight>
<weight id='1007'> lhapdf=325300 renscfact=0.5d0 facscfact=1d0 </weight>
<weight id='1008'> lhapdf=325300 renscfact=0.5d0 facscfact=2d0 </weight>
<weight id='1009'> lhapdf=325300 renscfact=0.5d0 facscfact=0.5d0 </weight>
</weightgroup>
</initrwgt>
EOF
}

export STARTDIR=$(pwd)
source LHAPDF/setup_lhapdf.sh
mkdir bg_lhe

cd POWHEG-BOX-V2/ttH
mkdir ttH_yt_inference
cd ttH_yt_inference
write_reweighting_file

wget https://github.com/cms-sw/genproductions/raw/refs/heads/master/bin/Powheg/production/2017/13TeV/Higgs/ttH_inclusive_hdamp_NNPDF31_13TeV_M125/ttH_inclusive_hdamp_NNPDF31_13TeV_M125.input -O powheg.input
sed -i -e "s/NEVENTS/10000/g" powheg.input
sed -i -e "s/SEED/42/g" powheg.input
sed -i -e "s/storeinfo_rwgt 0/storeinfo_rwgt 1/g" powheg.input
../pwhg_main

echo "rwl_add 1" >> powheg.input
echo "rwl_file 'pwg-rwl.dat'" >> powheg.input
echo "rwl_format_rwgt 1" >> powheg.input
../pwhg_main

mv -v pwgevents-rwgt.lhe $STARTDIR/bg_lhe/ttH_yt_inference.lhe

cd ..
mkdir ttH_yt_training
cd ttH_yt_training
write_reweighting_file

wget https://github.com/cms-sw/genproductions/raw/refs/heads/master/bin/Powheg/production/2017/13TeV/Higgs/ttH_ttTo2L2Nu_hdamp_NNPDF31_13TeV_M125/ttH_ttTo2L2Nu_hdamp_NNPDF31_13TeV_M125.input -O powheg.input
sed -i -e "s/NEVENTS/10000/g" powheg.input
sed -i -e "s/SEED/42/g" powheg.input
sed -i -e "s/storeinfo_rwgt 0/storeinfo_rwgt 1/g" powheg.input
../pwhg_main

echo "rwl_add 1" >> powheg.input
echo "rwl_file 'pwg-rwl.dat'" >> powheg.input
echo "rwl_format_rwgt 1" >> powheg.input
../pwhg_main

mv -v pwgevents-rwgt.lhe $STARTDIR/bg_lhe/ttH_yt_training.lhe

cd $STARTDIR/POWHEG-BOX-V2/hvq
mkdir ttbar_yt
cd ttbar_yt
write_reweighting_file

wget https://github.com/jfernan2/genproductions/raw/d0a0f5ae6b1f828b319f5419c75fb7e6682393fa/bin/Powheg/production/2017/13TeV/TT_hvq/TT_hdamp_NNPDF31_NNLO_dilepton.input -O powheg.input
sed -i -e "s/NEVENTS/10000/g" powheg.input
sed -i -e "s/SEED/42/g" powheg.input
sed -i -e "s/storeinfo_rwgt 0/storeinfo_rwgt 1/g" powheg.input
../pwhg_main

echo "rwl_add 1" >> powheg.input
echo "rwl_file 'pwg-rwl.dat'" >> powheg.input
echo "rwl_format_rwgt 1" >> powheg.input
../pwhg_main

cp -v pwgevents-rwgt.lhe $STARTDIR/bg_lhe/ttbar_yt.lhe

cd $STARTDIR