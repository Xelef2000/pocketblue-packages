// Apply recovered symbol names without inventing argument layouts/signatures.
// @category SurfaceDuo
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.label.DemanglerCmd;
import ghidra.app.util.demangler.DemanglerOptions;
public class DemangleTouchNames extends GhidraScript {
    public void run() throws Exception {
        DemanglerOptions options = new DemanglerOptions();
        options.setDoDisassembly(false);
        options.setApplySignature(false);
        options.setApplyCallingConvention(false);
        var functions = currentProgram.getFunctionManager().getFunctions(true);
        int count=0;
        while (functions.hasNext()) {
            monitor.checkCancelled();
            var f=functions.next();
            String name=f.getName();
            if (name.endsWith("_plt")) name=name.substring(0,name.length()-4);
            if (!name.startsWith("_Z")) continue;
            if(new DemanglerCmd(f.getEntryPoint(),name,options).applyTo(currentProgram,monitor)) count++;
        }
        println("Demangled "+count+" function names without changing signatures");
    }
}
