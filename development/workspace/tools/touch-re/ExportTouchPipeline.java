// Export selected stock touch functions and their direct call targets.
// @category SurfaceDuo
import ghidra.app.script.GhidraScript;
import ghidra.app.decompiler.DecompInterface;
import ghidra.app.decompiler.DecompileResults;
import ghidra.program.model.address.Address;
import ghidra.program.model.address.AddressSet;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.listing.Function;
import java.nio.file.*;
import java.nio.charset.StandardCharsets;
import java.util.*;

public class ExportTouchPipeline extends GhidraScript {
    public void run() throws Exception {
        String[] args = getScriptArgs();
        if (args.length < 1) throw new IllegalArgumentException("Output directory required");
        Path out = Paths.get(args[0]);
        Files.createDirectories(out);
        long[] defaults = {0x2e2248,0x2e29f4,0x2e2b68,0x2e64ac,0x2e4864,
            0x2e4114,0x2e67b0,0x337d0c,0x335608,0x332e24,0x5d07bc,
            0x5d0658,0x2d4678,0x2d99d4,0x2d4ea4};
        List<Long> addresses = new ArrayList<>();
        int timeout = 30;
        if (args.length > 1) {
            for (int i=1;i<args.length;i++) {
                if (args[i].startsWith("--timeout=")) timeout=Integer.parseInt(args[i].substring(10));
                else addresses.add(Long.decode(args[i]));
            }
        } else for (long a: defaults) addresses.add(a);
        DecompInterface decomp = new DecompInterface();
        if (!decomp.openProgram(currentProgram)) throw new Exception(decomp.getLastMessage());
        // These ELF images have their lowest PT_LOAD at virtual address zero.
        // Ghidra can rebase ET_DYN imports, so input addresses are ELF-relative.
        long imageBase = currentProgram.getImageBase().getOffset();
        Files.writeString(out.resolve("image-base.txt"), String.format("0x%x\n", imageBase));
        if (currentProgram.getName().equals("duo2-stock-touch-pristine.so")) {
            StringBuilder tables = new StringBuilder("table\tslot_offset\telf_target\tfunction\n");
            long[] bases = {0xc2d018, 0xc2cab8};
            for (long base: bases) {
                // Itanium ABI: skip offset-to-top and RTTI to reach the vptr.
                for (int slot=0; slot<16; slot++) {
                    long target = currentProgram.getMemory().getLong(toAddr(imageBase+base+16+slot*8));
                    Function f = getFunctionAt(toAddr(target));
                    tables.append(String.format("%x\t0x%x\t0x%x\t%s\n",base,slot*8,
                        target-imageBase,f==null?"<not a function>":f.getName(true)));
                }
            }
            Files.writeString(out.resolve("vtables.tsv"),tables.toString());
        }
        StringBuilder index = new StringBuilder("elf_address\tname\tstatus\tfile\n");
        try {
            for (long value: addresses) {
                monitor.checkCancelled();
                Address address = toAddr(imageBase + value);
                Function f = getFunctionAt(address);
                var subsequent = currentProgram.getFunctionManager().getFunctions(address.add(1), true);
                Function next = subsequent.hasNext() ? subsequent.next() : null;
                Address end = next == null ? address.add(0x10000) : next.getEntryPoint().subtract(1);
                DisassembleCommand cmd = new DisassembleCommand(address, new AddressSet(address,end), true);
                cmd.enableCodeAnalysis(false);
                if (!cmd.applyTo(currentProgram, monitor))
                    println("Disassembly warning at " + address + ": " + cmd.getStatusMsg());
                if (f == null) {
                    f = createFunction(address, null);
                }
                if (f == null) throw new Exception("No function at " + address);
                f.setBody(new AddressSet(address,end));
                String stem = String.format("%08x", value);
                println("Decompiling " + stem + " through " + end + " (" + f.getName() + ")");
                DecompileResults result = decomp.decompileFunction(f, timeout, monitor);
                String status = result.decompileCompleted() ? "OK" : result.getErrorMessage();
                status = status.replace('\t', ' ').replace('\n', ' ').replace('\r', ' ');
                index.append(stem+"\t"+f.getName(true)+"\t"+status+"\t"+
                    (result.decompileCompleted()?stem+".c":"")+"\n");
                if (result.decompileCompleted()) {
                    Files.write(out.resolve(stem+".c"), result.getDecompiledFunction().getC().getBytes(StandardCharsets.UTF_8));
                } else {
                    Files.deleteIfExists(out.resolve(stem+".c"));
                }
                List<String> calls = new ArrayList<>();
                for (Function callee: f.getCalledFunctions(monitor))
                    calls.add(callee.getEntryPoint()+"\t"+callee.getName(true));
                Collections.sort(calls);
                Files.write(out.resolve(stem+".calls.tsv"), calls, StandardCharsets.UTF_8);
                println(stem+" "+f.getName(true)+" "+status);
            }
        } finally {
            decomp.dispose();
            Files.write(out.resolve("index.tsv"),index.toString().getBytes(StandardCharsets.UTF_8));
        }
    }
}
