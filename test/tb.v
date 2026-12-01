`default_nettype none
`timescale 1ns / 1ps

/* This testbench just instantiates the module and makes some convenient wires
   that can be driven / tested by the cocotb test.py.
*/
module tb ();

  // Dump the signals to a FST file. You can view it with gtkwave or surfer.
  initial begin
    $dumpfile("tb.fst");
    $dumpvars(0, tb);
    #1;
  end

  // Wire up the inputs and outputs:
  reg clk;
  reg rst_n;
  reg ena;
  reg [7:0] ui_in;
  reg [7:0] uio_in;
  wire [7:0] uo_out;
  wire [7:0] uio_out;
  wire [7:0] uio_oe;

  // Demo-screenshot aliases: per-bit names for the pins used in docs/shots.
  // Pure wires with no functional effect. Save files name these directly
  // because GTKWave 3.3.104's save parser rejects single-bit selects.
  wire sclk   = ui_in[0];
  wire cs_n   = ui_in[1];
  wire mosi   = ui_in[2];
  wire enc_a  = ui_in[3];
  wire enc_b  = ui_in[4];
  wire m_en   = ui_in[5];
  wire step   = uo_out[0];
  wire dir    = uo_out[1];
  wire drv_en = uo_out[2];
  wire irq    = uo_out[3];
  wire miso   = uo_out[6];
`ifdef GL_TEST
  wire VPWR = 1'b1;
  wire VGND = 1'b0;
`endif

`ifdef SDF_ANNOTATE
  // SDF-annotated gate sim (#15): GDS job stages the chosen corner SDF
  // at test/gate_level.sdf (sibling of gate_level_netlist.v). make is
  // invoked with -C test so this relative path resolves in both
  // sim_build/rtl and sim_build/sdf runs. Icarus applies real
  // cell+wire delays instead of UNIT_DELAY.
  initial begin
    $sdf_annotate("gate_level.sdf", tb.user_project, "sdf.log", "TOOL_CONTROL");
  end
`endif

  tt_um_j_xu0_stepper user_project (

      // Include power ports for the Gate Level test:
`ifdef GL_TEST
      .VPWR(VPWR),
      .VGND(VGND),
`endif

      .ui_in  (ui_in),    // Dedicated inputs
      .uo_out (uo_out),   // Dedicated outputs
      .uio_in (uio_in),   // IOs: Input path
      .uio_out(uio_out),  // IOs: Output path
      .uio_oe (uio_oe),   // IOs: Enable path (active high: 0=input, 1=output)
      .ena    (ena),      // enable - goes high when design is selected
      .clk    (clk),      // clock
      .rst_n  (rst_n)     // not reset
  );

endmodule
