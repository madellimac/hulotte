# Tutorial

Three steps, from an empty folder to a synthesized hardware block. Each page builds on the previous one and
shows the real output of the commands.

1. [First project](first_project.md): generate a StreamPU chain, build it and run its test.
2. [A hardware block](hardware_block.md): add a SystemVerilog block simulated by Verilator, measure its cycles
   and record its waveforms.
3. [Check and synthesize](check_and_synthesize.md): record that the simulation checked the RTL, synthesize it
   with Odatix and read the report.

You need Hulotte, StreamPU and, from step 2, Verilator: see [Installation](../install.md). Step 3 needs Odatix
and Vivado.
