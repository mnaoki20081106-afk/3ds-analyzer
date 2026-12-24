// Runs before auto-analysis: defines UTF-8 strings and seeds function entry points.
// args: functions.txt strings.txt names.txt  (names.txt entries marked 'noreturn' are applied here)
//@category 3DS
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.Address;
import ghidra.program.model.data.*;
import java.nio.file.*;

public class PreSeed extends GhidraScript {
    @Override
    public void run() throws Exception {
        String[] a = getScriptArgs();
        int ns = 0, nf = 0;
        for (String l : Files.readAllLines(Path.of(a[1]))) {
            String[] p = l.split(" ");
            try {
                currentProgram.getListing().createData(toAddr(Long.parseLong(p[0], 16)),
                    StringUTF8DataType.dataType, Integer.parseInt(p[1]));
                ns++;
            } catch (Exception e) { }
        }
        for (String l : Files.readAllLines(Path.of(a[0]))) {
            Address ad = toAddr(Long.parseLong(l, 16));
            if (getInstructionAt(ad) == null) disassemble(ad);
            if (getFunctionAt(ad) == null && createFunction(ad, null) != null) nf++;
        }
        for (String l : Files.readAllLines(Path.of(a[2]))) {
            String[] p = l.replaceFirst("#.*", "").trim().split("\\s+");
            if (p.length == 3 && p[2].equals("noreturn")) getFunctionAt(toAddr(Long.parseLong(p[0], 16))).setNoReturn(true);
        }
        setAnalysisOption(currentProgram, "ARM Aggressive Instruction Finder", "false");
        setAnalysisOption(currentProgram, "Decompiler Parameter ID", "false");
        println("PreSeed: strings=" + ns + " functions=" + nf);
    }
}
