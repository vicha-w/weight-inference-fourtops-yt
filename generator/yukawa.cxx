#include "Hathor.h"
#include "HathorPdf.h"
#include <iostream>
#include <fstream>
#include <math.h>


using namespace std;

int main()
{
    double mt = 172.15;
    //Lhapdf lhapdf("MSTW2008nnlo68cl");
    Lhapdf lhapdf("NNPDF30_nlo_as_0118");

    double yt_min = 0.;
    double yt_step = 0.25;
    int yt_bins = 16;
    double y_range = 6;
    double y_step = 0.01;
    double mass_min = 350.;
    double mass_step = 10.;
    int mass_bins = 265;

    double yt;
    double dsigmaWeakgg, dsigmagg;
    double dsigmaWeakuu, dsigmaWeakdd, dsigmaqq;

    Hathor* CrossSectionArray[yt_bins+1];
    for (int yt_bin = 0; yt_bin <= yt_bins; yt_bin++)
    {
        yt = yt_bin*yt_step + yt_min;
        CrossSectionArray[yt_bin] = new Hathor(lhapdf);
        CrossSectionArray[yt_bin]->setColliderType(Hathor::PP);
        CrossSectionArray[yt_bin]->setSqrtShad(13000);
        CrossSectionArray[yt_bin]->setScheme(Hathor::LO | Hathor::NLO | Hathor::NNLO);
        CrossSectionArray[yt_bin]->setPrecision(Hathor::HIGH);
        CrossSectionArray[yt_bin]->setLambdat(yt);
    }

    printf("m_tt,rapidity,density,");
    for (int yt_bin = 0; yt_bin <= yt_bins; yt_bin++)
    {
        yt = yt_bin*yt_step + yt_min;
        printf("dsigmaWeakgg_%.2f,dsigmagg_%.2f,K_gg_%.2f,dsigmaqq_%.2f,dsigmaWeakuu_%.2f,K_uu_%.2f,dsigmaWeakdd_%.2f,K_dd_%.2f",yt,yt,yt,yt,yt,yt,yt,yt);
        if (yt_bin != yt_bins) printf(",");
    }
    printf("\n");

    for (int m_bin = 0; m_bin <= mass_bins; m_bin++)
    {
        double ttbar_mass = mass_min + m_bin*mass_step;
        double y_limit;
        y_limit = log(ttbar_mass + sqrt(ttbar_mass*ttbar_mass - mt*mt));
        y_limit -= log(ttbar_mass - sqrt(ttbar_mass*ttbar_mass - mt*mt));
        y_limit = y_limit / 2;
        //int y_startbin = floor(y_limit / y_step);
        //if (y_startbin > y_bins) y_startbin = y_bins;
        for (int y_bin = -floor(y_range/y_step); y_bin <= floor(y_range/y_step); y_bin++)
        {
            double rapidity = y_bin*y_step;
            double cos_theta = 1/sqrt(1-4*(mt*mt)/(ttbar_mass*ttbar_mass)) * (exp(rapidity)-1)/(exp(rapidity)+1);
            if (abs(cos_theta) > 1) continue;
            double density = ttbar_mass * sqrt(ttbar_mass*ttbar_mass/4 - mt*mt) / ((1-cos_theta*cos_theta)*ttbar_mass*ttbar_mass/4 + mt*mt*cos_theta*cos_theta);
            density = 1 / density;
            printf("%4.0f,%5.2f,%7.4f,", ttbar_mass, rapidity, density);
            
            for (int yt_bin = 0; yt_bin <= yt_bins; yt_bin++)
            {
                //yt = yt_bin*yt_step + yt_min;

                dsigmaWeakgg = CrossSectionArray[yt_bin]->dsigmaWeakgg(mt, ttbar_mass*ttbar_mass, cos_theta);
                dsigmagg = CrossSectionArray[yt_bin]->dsigmagg(mt, ttbar_mass*ttbar_mass, cos_theta);
                CrossSectionArray[yt_bin]->dsigmaWeakqq(mt, ttbar_mass*ttbar_mass, cos_theta, dsigmaWeakuu, dsigmaWeakdd);
                dsigmaqq = CrossSectionArray[yt_bin]->dsigmaqq(mt, ttbar_mass*ttbar_mass, cos_theta);

                printf("%7.3f,%7.3f,%7.5f,", dsigmaWeakgg, dsigmagg, dsigmaWeakgg/dsigmagg);
                printf("%7.3f,", dsigmaqq);
                printf("%7.3f,%7.5f,", dsigmaWeakuu, dsigmaWeakuu/dsigmaqq);
                printf("%7.3f,%7.5f", dsigmaWeakdd, dsigmaWeakdd/dsigmaqq);
                if (yt_bin != yt_bins) printf(",");
            }
            printf("\n");
        }
    }
}