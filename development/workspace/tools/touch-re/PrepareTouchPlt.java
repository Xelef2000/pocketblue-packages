// Recover PLT function boundaries and thunk targets without whole-file analysis.
// Input is GNU aarch64-linux-gnu-objdump -d -j .plt output (not demangled).
// @category SurfaceDuo
import ghidra.app.script.GhidraScript;
import ghidra.app.cmd.disassemble.DisassembleCommand;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.Function;
import ghidra.program.model.symbol.SourceType;
import java.nio.file.*;
import java.util.*;
import java.util.regex.*;

public class PrepareTouchPlt extends GhidraScript {
    public void run() throws Exception {
        String text = Files.readString(Paths.get(getScriptArgs()[0]));
        Matcher matches = Pattern.compile("(?m)^([0-9a-f]+) <(.+)@plt>:").matcher(text);
        Set<String> noreturn = Set.of("__stack_chk_fail", "_Unwind_Resume", "__cxa_throw",
            "__cxa_rethrow", "abort", "exit", "_exit", "_ZSt9terminatev");
        int count = 0;
        while (matches.find()) {
            monitor.checkCancelled();
            String name = matches.group(2);
            Address addr = currentProgram.getImageBase().add(Long.parseLong(matches.group(1),16));
            AddressSet body = new AddressSet(addr,addr.add(15));
            DisassembleCommand cmd = new DisassembleCommand(addr,body,true);
            cmd.enableCodeAnalysis(false);
            cmd.applyTo(currentProgram,monitor);
            Function target = null;
            var symbols = currentProgram.getSymbolTable().getSymbols(name);
            while (symbols.hasNext()) {
                var symbol = symbols.next();
                if (symbol.getObject() instanceof Function) {
                    Function candidate = (Function)symbol.getObject();
                    if (!candidate.getEntryPoint().equals(addr)) { target=candidate; break; }
                }
            }
            Function f = getFunctionAt(addr);
            if (f==null) f=createFunction(addr,name+"_plt");
            if (f==null) throw new Exception("Cannot create PLT function at "+addr);
            f.setBody(body);
            if (target!=null) f.setThunkedFunction(target);
            else f.setName(name+"_plt",SourceType.USER_DEFINED);
            if (noreturn.contains(name)) f.setNoReturn(true);
            count++;
        }
        println("Prepared "+count+" PLT functions");
    }
}
