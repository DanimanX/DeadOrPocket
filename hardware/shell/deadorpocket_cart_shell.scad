// DeadOrPocket Compute Cartridge — Parametric 3D-Printable Enclosure (OpenSCAD)
// Fits standard Analogue Pocket / Game Boy cartridge slot (5V sense shoulder preserved!)
// Print in PLA/PETG/Resin (0.16 mm layer height, no supports needed when laid flat).

$fn = 36;

// External Cartridge Dimensions (mm)
cart_w        = 60.5;   // Fits 61.0 mm Pocket cartridge bay cleanly
cart_lower_h  = 39.0;   // Portion inserted inside Analogue Pocket slot
cart_upper_h  = 40.0;   // Extended upper housing above Pocket top lip (like GB Camera)
cart_total_h  = cart_lower_h + cart_upper_h; // 79.0 mm total
cart_lower_t  = 7.8;    // Standard GB/GBC cartridge thickness (keeps 5V sense switch active!)
cart_upper_t  = 14.6;   // Rear bulge above the Pocket: BGA + 0.5 mm gap pad + 0.5 mm Al spreader + LiPo 503035 (5.0 mm)
                        // (was 11.5 before the Rev B battery power path)
wall          = 1.6;
pcb_t         = 1.0;

// Rev B: 1S LiPo pack (503035, 5.0 x 30 x 35 mm, ~500 mAh, 3-wire with 10k NTC) in the rear half,
// stacked over the component side: PCB top -> BGA (2.1) -> gap pad (0.5) -> Al spreader (0.5) -> Kapton -> LiPo.
// Shell coordinates: x from the left wall, y from the bottom (edge-finger) end. PCB x = KiCad x - 98.5, y = 177 - KiCad y.
bat_l         = 35.0;   // along x
bat_w         = 30.0;   // along y
bat_t         = 5.0;
bat_x0        = 13.5;   // KiCad x 112 .. 147
bat_y0        = 46.0;   // KiCad y 101 .. 131 (entirely in the upper housing, outside the Pocket)
rib_h         = 2.5;

module half_shell(is_front = true) {
    difference() {
        union() {
            // Lower slot tongue (standard GB/GBC 5V geometry - NO GBA notch!)
            cube([cart_w, cart_lower_h, cart_lower_t / 2]);
            // Upper electronics housing (slightly thicker on rear side to clear Pocket back)
            translate([0, cart_lower_h - 1.0, 0])
                cube([cart_w, cart_upper_h + 1.0, is_front ? (cart_lower_t / 2) : (cart_upper_t - cart_lower_t / 2)]);
        }
        // Inner PCB cavity
        translate([wall, 12.0, wall])
            cube([cart_w - 2*wall, cart_total_h - 12.0 - wall, 12.0]);
        // Bottom 32-pin gold edge finger opening
        translate([3.5, -0.5, wall])
            cube([cart_w - 7.0, 13.0, 10.0]);
        // Side USB-C Auxiliary Power Cutout (Right side, y = 45 mm)
        translate([cart_w - wall - 1.0, 41.0, wall])
            cube([wall + 2.0, 9.6, 4.0]);
        // Side MicroSD Slot (Left side, y = 62 mm) — 100% Flush / Recessed design
        // Card sits 0.5 mm recessed INSIDE shell with an ergonomic fingernail crescent notch
        translate([-1.0, 55.5, wall])
            cube([wall + 2.0, 14.0, 2.6]);
        translate([0.5, 62.5, wall + 1.3])
            cylinder(r = 5.0, h = 4.0, center = true, $fn = 24);
        // Recessed Tactile Reset Pinhole (Right side, y = 56 mm)
        translate([cart_w - wall - 1.0, 56.0, 3.0])
            rotate([0, 90, 0]) cylinder(h = wall + 2.0, d = 2.2);
        // 4 Diagnostic LED Light-Pipe Windows (Top edge, front half only)
        if (is_front) {
            for (i = [0:3]) {
                translate([22.0 + i*5.0, cart_total_h - 5.5, -0.5])
                    cylinder(h = wall + 1.0, d = 2.0);
            }
        }
        // Rear half: vent slots on the top edge above the BGA/battery stack + JST-SH cable notch
        if (!is_front) {
            for (i = [0:5])
                translate([16.0 + i*5.0, cart_total_h - wall - 0.5, wall + 1.0])
                    cube([2.0, wall + 1.0, cart_upper_t - cart_lower_t/2 - wall - 2.0]);
        }
        // M2.5 screw bosses through-holes
        for (mx = [7.5, cart_w - 7.5]) {
            translate([mx, 35.5, -0.5]) cylinder(h = 15.0, d = is_front ? 2.6 : 2.1);
        }
    }
}

// Battery retention: four L-shaped corner ribs on the inside of the rear (thick) half
module battery_ribs() {
    c = 0.3; // clearance around the pack
    for (cx = [0, 1], cy = [0, 1]) {
        x = bat_x0 - c - 1.2 + cx * (bat_l + 2*c + 1.2);
        y = bat_y0 - c - 1.2 + cy * (bat_w + 2*c + 1.2);
        translate([x, y + (cy ? -4.8 : 0), wall]) cube([1.2, 6.0, rib_h]);
        translate([x + (cx ? -4.8 : 0), y, wall]) cube([6.0, 1.2, rib_h]);
    }
}

// Render front & back halves side-by-side ready for slicing
translate([0, 0, 0])          half_shell(true);
// The rear half is printed interior-up and flipped over the PCB component side at assembly, so it is
// modelled in PCB top-view coordinates and mirrored here; otherwise its USB-C / microSD / reset
// openings and the battery bay end up on the wrong side once closed.
translate([2*cart_w + 8, 0, 0]) mirror([1, 0, 0]) { half_shell(false); battery_ribs(); }
