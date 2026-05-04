#!/bin/bash
#
# Sets up the generator chain necessary for this work.
# Requires GCC and Python

# What is the Python version?
export PYTHONVER=$(python3 --version | awk '{print $2}' | cut -d. -f-2)

# What is this start directory?
export STARTDIR=$(pwd)

echo "Setting up MadGraph5"
if [ -f MG5_aMC_v3.7.0.tar.gz ]
then
	echo "MG5_aMC_v3.7.0.tar.gz found. Skipping download..."
else
	wget https://launchpad.net/mg5amcnlo/3.0/3.6.x/+download/MG5_aMC_v3.7.0.tar.gz -O MG5_aMC_v3.7.0.tar.gz
	if [ $? -ne 0 ]
	then
		echo "Uh oh. Downloading MadGraph5 from Launchpad seems to return an error."
		echo "Please download the file manually from"
		echo
		echo "https://launchpad.net/mg5amcnlo/3.0/3.6.x/+download/MG5_aMC_v3.7.0.tar.gz"
		echo
		echo "and try again with this script later."
		exit
	fi
fi
tar xvf MG5_aMC_v3.7.0.tar.gz
cd MG5_aMC_v3.7.0
wget https://github.com/cms-sw/genproductions/raw/refs/heads/mg35x/bin/MadGraph5_aMCatNLO/patches/0006-add-central-weights.patch
git apply 0006-add-central-weights.patch
cd ..

echo "Setting up LHAPDF"
wget https://lhapdf.hepforge.org/downloads/?f=LHAPDF-6.5.6.tar.gz -O LHAPDF-6.5.6.tar.gz
tar xvf LHAPDF-6.5.6.tar.gz
mkdir LHAPDF
cd LHAPDF-6.5.6
./configure --prefix=$(realpath ../LHAPDF)
make -j4
PYTHONPATH=${PYTHONPATH}:$(realpath ../LHAPDF)/lib/python${PYTHONVER}/site-packages make install
cd ../LHAPDF
echo 'export PATH=$PATH:'$(realpath ../LHAPDF)/bin > setup_lhapdf.sh
echo 'export LD_LIBRARY_PATH=$LD_LIBRARY_PATH:'$(realpath ../LHAPDF)/lib >> setup_lhapdf.sh
echo 'export PYTHONPATH=$PYTHONPATH:'$(realpath ../LHAPDF)/lib/python${PYTHONVER}/site-packages >> setup_lhapdf.sh
ls
source ./setup_lhapdf.sh

echo "Installing necessary PDFs"
for pdfset in NNPDF31_nnlo_as_0118 NNPDF31_nnlo_as_0118_mc_hessian_pdfas
do
	echo "Installing $pdfset"
	lhapdf install $pdfset
done

cd $STARTDIR
echo "Setting up POWHEG"
git clone https://gitlab.com/POWHEG-BOX/V2/POWHEG-BOX-V2.git
cd POWHEG-BOX-V2
git submodule update --remote --init hvq
git submodule update --remote --init ttH
cd hvq
CPATH=${CPATH}:$(lhapdf-config --includedir) make
cd ../ttH
CPATH=${CPATH}:$(lhapdf-config --includedir) make

cd $STARTDIR
echo "Setting up HATHOR"
wget https://www.physik.hu-berlin.de/de/pep/tools/Hathor-2.1-b3.tar.gz
tar xvf Hathor-2.1-b3.tar.gz
cd Hathor-2.1-b3/
# LHAPDF v6.5.6 has a --incdir flag bug
sed -i -e "s/--incdir/--includedir/g" lib/makefile
sed -i -e "s/--incdir/--includedir/g" makefile
# Add -std=legacy flag for Fortran compilations.
sed -i -e 's/FFLAGS := -ffixed-line-length-132/FFLAGS := -ffixed-line-length-132 -std=legacy/g' lib/makefile
# Passing FFLAGS from the makefile in lib directory to a _separate_ makefile in src
sed -i -e 's@make@make --eval="FFLAGS=$(FFLAGS)"@g' lib/makefile
# HATHOR 2.1-b3 has a bug where setLambdat is not implemented.
sed -i -e "29i\ \ void setLambdat(double newval){weak.setLambdat(newval);};" src/Hathor/Hathor.h
# libfortranbegin is now obsolete...
sed -i -e "s/-lgfortranbegin//g" lib/makefile
sed -i -e "s/-lgfortranbegin//g" makefile
cd lib
LHAPDF=$STARTDIR/LHAPDF/ make
cd ..
echo "yukawa = yukawa" >> makefile
cp -v $STARTDIR/yukawa.cxx .
LHAPDF=$STARTDIR/LHAPDF/ make yukawa