// Offline detector replay. No tracking, validation, uinput, or compositor.
#include <contacts/detection/detector.hpp>
#include <contacts/tracking/tracker.hpp>
#include <contacts/stability/stabilizer.hpp>
#include <fstream>
#include <iostream>
#include <iomanip>
#include <cstring>

int main(int argc, char **argv) {
    if (argc != 2 && argc != 3) return 2;
    std::ifstream in(argv[1], std::ios::binary);
    if (!in) return 2;
    iptsd::contacts::detection::Config<double> cfg;
    cfg.normalize = true;
    cfg.use_boundary_centroid = true;
    cfg.activation_threshold = 16.0/255;
    cfg.deactivation_threshold = 12.0/255;
    cfg.neutral_value_backoff = 16;
    iptsd::contacts::detection::Detector<double> left(cfg), right(cfg);
    // Optional sensitivity experiment: normalized positional deadband only.
    // Not a claim to reproduce live size/orientation/validity settings.
    iptsd::contacts::tracking::Tracker<double> trackers[2];
    iptsd::contacts::stability::Config<double> stability;
    bool gate_mode = false;
    if (argc == 3) {
        const std::string mode(argv[2]);
        gate_mode = mode=="full" || mode=="noorientation" || mode=="nosize";
        if (gate_mode) {
            // Read-only D6 metadata report 0x06: 8521/12020 in 0.01mm.
            const double diagonal = std::hypot(8.521,12.020);
            stability.position_threshold = Vector2<double>{.04/diagonal,2/diagonal};
            if (mode!="nosize") stability.size_threshold = Vector2<double>{.1/diagonal,.5/diagonal};
            if (mode!="noorientation") stability.orientation_threshold = Vector2<double>{1.0/180,15.0/180};
        } else {
            const double threshold = std::stod(argv[2]);
            if (!std::isfinite(threshold) || threshold < 0) return 2;
            stability.position_threshold = Vector2<double>{threshold, 2.0};
        }
    }
    iptsd::contacts::stability::Stabilizer<double> stabilizers[2] = {stability, stability};
    size_t total=0, unstable=0;
    std::cout << std::setprecision(15);
    while (true) {
        unsigned char header[10];
        in.read(reinterpret_cast<char *>(header), 10);
        if (!in.gcount()) break;
        if (in.gcount() != 10) return 3;
        uint64_t ns=0;
        for (int i=0;i<8;i++) ns |= uint64_t(header[i]) << (8*i);
        size_t length=header[8] | (size_t(header[9])<<8);
        std::vector<unsigned char> report(length);
        if (!in.read(reinterpret_cast<char *>(report.data()), length)) return 3;
        if (length<687 || (report[0]!=0x0a && report[0]!=0x3c) ||
            report[679]!=21 || report[680]!=30) return 4;
        // D6 frame layout verified against existing capture reader.
        const double zmin=report[685], zmax=report[686] ? report[686] : 255;
        if (zmax<=zmin) return 4;
        Image<double> heatmap(21,30);
        for (int y=0;y<21;y++) for (int x=0;x<30;x++)
            heatmap(y,x)=1.0-(report[26+y*30+x]-zmin)/(zmax-zmin);
        std::vector<iptsd::contacts::Contact<double>> contacts;
        (report[0]==0x3c ? left : right).detect(heatmap,contacts);
        if (argc == 3) {
            const int panel = report[0]==0x3c ? 0 : 1;
            trackers[panel].track(contacts);
            stabilizers[panel].stabilize(contacts);
        }
        total += contacts.size();
        if (gate_mode) {
            unstable += std::count_if(contacts.begin(),contacts.end(),[](const auto &c){return !c.stable.value_or(true);});
            std::erase_if(contacts,[](const auto &c){return !c.stable.value_or(true);});
        }
        std::cout << ns << ' ' << (report[0]==0x3c?0:1) << ' ' << contacts.size();
        for (const auto &c:contacts)
            std::cout << ' ' << c.mean.y() << ' ' << c.mean.x();
        std::cout << '\n';
    }
    std::cerr << "contacts=" << total << " unstable=" << unstable << '\n';
}
