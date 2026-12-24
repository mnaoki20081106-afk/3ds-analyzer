// Runs after auto-analysis: names SVC wrappers, applies names.txt, decompiles everything.
// args: outdir [names.txt]
//@category 3DS
import ghidra.app.decompiler.*;
import ghidra.app.decompiler.parallel.*;
import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.data.StringDataInstance;
import ghidra.program.model.listing.*;
import ghidra.program.model.symbol.*;
import ghidra.util.task.TaskMonitor;
import java.io.*;
import java.nio.file.*;
import java.util.*;

public class ExportC extends GhidraScript {
    static final Map<Integer, String> SVC = new HashMap<>();
    static {
        String t = "1 ControlMemory,2 QueryMemory,3 ExitProcess,4 GetProcessAffinityMask,5 SetProcessAffinityMask," +
            "6 GetProcessIdealProcessor,7 SetProcessIdealProcessor,8 CreateThread,9 ExitThread,a SleepThread," +
            "b GetThreadPriority,c SetThreadPriority,d GetThreadAffinityMask,e SetThreadAffinityMask," +
            "f GetThreadIdealProcessor,10 SetThreadIdealProcessor,11 GetProcessorID,12 Run,13 CreateMutex," +
            "14 ReleaseMutex,15 CreateSemaphore,16 ReleaseSemaphore,17 CreateEvent,18 SignalEvent,19 ClearEvent," +
            "1a CreateTimer,1b SetTimer,1c CancelTimer,1d ClearTimer,1e CreateMemoryBlock,1f MapMemoryBlock," +
            "20 UnmapMemoryBlock,21 CreateAddressArbiter,22 ArbitrateAddress,23 CloseHandle," +
            "24 WaitSynchronization,25 WaitSynchronizationN,26 SignalAndWait,27 DuplicateHandle,28 GetSystemTick," +
            "29 GetHandleInfo,2a GetSystemInfo,2b GetProcessInfo,2c GetThreadInfo,2d ConnectToPort," +
            "2e SendSyncRequest1,2f SendSyncRequest2,30 SendSyncRequest3,31 SendSyncRequest4,32 SendSyncRequest," +
            "33 OpenProcess,34 OpenThread,35 GetProcessId,36 GetProcessIdOfThread,37 GetThreadId," +
            "38 GetResourceLimit,39 GetResourceLimitLimitValues,3a GetResourceLimitCurrentValues," +
            "3b GetThreadContext,3c Break,3d OutputDebugString,3e ControlPerformanceCounter," +
            "47 CreatePort,48 CreateSessionToPort,49 CreateSession,4a AcceptSession,4f ReplyAndReceive," +
            "50 BindInterrupt,51 UnbindInterrupt,52 InvalidateProcessDataCache,53 StoreProcessDataCache," +
            "54 FlushProcessDataCache,55 StartInterProcessDma,56 StopDma,57 GetDmaState,58 RestartDma," +
            "60 DebugActiveProcess,61 BreakDebugProcess,62 TerminateDebugProcess,63 GetProcessDebugEvent," +
            "64 ContinueDebugEvent,65 GetProcessList,66 GetThreadList,67 GetDebugThreadContext," +
            "68 SetDebugThreadContext,69 QueryDebugProcessMemory,6a ReadProcessMemory,6b WriteProcessMemory," +
            "6c SetHardwareBreakPoint,6d GetDebugThreadParam,70 ControlProcessMemory,71 MapProcessMemory," +
            "72 UnmapProcessMemory,73 CreateCodeSet,75 CreateProcess,76 TerminateProcess,77 SetProcessResourceLimits," +
            "78 CreateResourceLimit,79 SetResourceLimitValues,7b Backdoor,7c KernelSetState,7d QueryProcessMemory," +
            // Luma3DS custom SVCs
            "80 CustomBackdoor,90 ConvertVAToPA,91 FlushDataCacheRange,92 FlushEntireDataCache," +
            "93 InvalidateInstructionCacheRange,94 InvalidateEntireInstructionCache,a0 MapProcessMemoryEx," +
            "a1 UnmapProcessMemoryEx,a2 ControlMemoryEx,a3 ControlMemoryUnsafe,b0 ControlService,b1 CopyHandle," +
            "b2 TranslateHandle,b3 ControlProcess";
        for (String s : t.split(",")) { String[] p = s.split(" "); SVC.put(Integer.parseInt(p[0], 16), p[1]); }
    }

    @Override
    public void run() throws Exception {
        String[] args = getScriptArgs();
        File out = new File(args[0]); out.mkdirs();
        FunctionManager fm = currentProgram.getFunctionManager();
        Listing li = currentProgram.getListing();

        for (Function f : fm.getFunctions(true)) {
            Integer id = null; int n = 0, svcs = 0;
            for (Instruction i : li.getInstructions(f.getBody(), true)) {
                n++;
                String m = i.getMnemonicString();
                if (m.startsWith("swi") || m.startsWith("svc")) {
                    svcs++;
                    id = (int) i.getScalar(0).getUnsignedValue();
                    i.setComment(CommentType.EOL, "svc" + SVC.getOrDefault(id, String.format("_0x%X", id)));
                }
            }
            if (svcs == 1 && n <= 16 && f.getSymbol().getSource() == SourceType.DEFAULT)
                f.setName("svc" + SVC.getOrDefault(id, String.format("_0x%X", id)) , SourceType.ANALYSIS);
        }
        if (args.length > 1) {
            for (String l : Files.readAllLines(Path.of(args[1]))) {
                l = l.replaceFirst("\\s*#.*", "").trim();
                if (l.isEmpty()) continue;
                String[] p = l.split("\\s+");
                Address a = toAddr(Long.parseLong(p[0], 16));
                Function f = getFunctionAt(a);
                if (f == null) println("names: no function at " + a);
                else f.setName(p[1], SourceType.USER_DEFINED);
            }
        }

        List<Function> fns = new ArrayList<>();
        for (Function f : fm.getFunctions(true)) if (!f.isExternal()) fns.add(f);
        Map<Address, String> res = Collections.synchronizedMap(new TreeMap<>());
        List<String> failed = Collections.synchronizedList(new ArrayList<>());
        DecompilerCallback<Void> cb = new DecompilerCallback<Void>(currentProgram, d -> {
            DecompileOptions o = new DecompileOptions(); o.grabFromProgram(currentProgram); d.setOptions(o);
        }) {
            @Override
            public Void process(DecompileResults r, TaskMonitor m) {
                Function f = r.getFunction();
                if (r.decompileCompleted()) res.put(f.getEntryPoint(), r.getDecompiledFunction().getC());
                else failed.add(f.getEntryPoint() + " " + f.getName() + " " + r.getErrorMessage());
                return null;
            }
        };
        cb.setTimeout(180);
        ParallelDecompiler.decompileFunctions(cb, fns, monitor);
        cb.dispose();

        // Link order keeps each library contiguous; boundaries are specific to this build (approximate).
        long[] lim = {0x07061000L, 0x070b9814L, 0x070fa5dcL, 0x07137c00L, 0x0713b900L, 0x07141858L, 0x07146000L, 0xffffffffL};
        String[] mod = {"01_plugin", "02_ctrpf", "03_libcurl", "04_mbedtls", "05_zlib", "06_libctru", "07_libstdcxx", "08_newlib_libgcc"};
        PrintWriter[] cs = new PrintWriter[mod.length];
        for (int i = 0; i < mod.length; i++) cs[i] = pw(out, mod[i] + ".c");
        try (PrintWriter fl = pw(out, "functions.tsv");
             PrintWriter st = pw(out, "strings.tsv"); PrintWriter as = pw(out, "disassembly.s")) {
            fl.println("address\tmodule\tname\tsize\tcallers\tcallees\tstrings");
            for (Function f : fns) {
                Address e = f.getEntryPoint();
                StringBuilder ss = new StringBuilder();
                Set<Address> seen = new LinkedHashSet<>();
                for (Instruction i : li.getInstructions(f.getBody(), true))
                    for (Reference r : i.getReferencesFrom()) {
                        Address to = r.getToAddress(); Data d = li.getDataAt(to);
                        if (d != null && d.isPointer() && d.getValue() instanceof Address p) { to = p; d = li.getDataAt(to); }
                        if (d != null && d.hasStringValue() && seen.add(to)) ss.append(" | ").append(esc(str(d)));
                    }
                String s = ss.length() > 3 ? ss.substring(3) : "";
                Set<Function> callers = f.getCallingFunctions(monitor), callees = f.getCalledFunctions(monitor);
                int k = 0; while (e.getOffset() >= lim[k]) k++;
                PrintWriter c = cs[k];
                fl.printf("%s\t%s\t%s\t%d\t%d\t%d\t%s%n", e, mod[k], f.getName(), f.getBody().getNumAddresses(), callers.size(), callees.size(), s);
                c.printf("// ==== %s  %s  size=%d callers=%d%n%s%n", e, f.getName(), f.getBody().getNumAddresses(),
                    callers.size(), res.getOrDefault(e, "// DECOMPILE FAILED\n"));
                as.printf("%n; ==== %s %s%n", e, f.getName());
                for (Instruction i : li.getInstructions(f.getBody(), true)) {
                    String cm = i.getComment(CommentType.EOL);
                    as.printf("%s  %s%s%n", i.getAddress(), i, cm == null ? "" : "  ; " + cm);
                }
            }
            st.println("address\tstring\treferenced_by");
            for (Data d : li.getDefinedData(true)) {
                if (!d.hasStringValue()) continue;
                Set<String> by = new TreeSet<>();
                for (Reference r : getReferencesTo(d.getAddress())) {
                    Function f = fm.getFunctionContaining(r.getFromAddress());
                    if (f != null) by.add(f.getName());
                }
                st.printf("%s\t%s\t%s%n", d.getAddress(), esc(str(d)), String.join(",", by));
            }
        }
        for (PrintWriter w : cs) w.close();
        for (String s : failed) println("FAILED " + s);
        println("ExportC: functions=" + fns.size() + " decompiled=" + res.size() + " failed=" + failed.size());
    }
    String str(Data d) { String s = StringDataInstance.getStringDataInstance(d).getStringValue(); return s == null ? "" : s; }
    String esc(String s) { return s.replace("\\", "\\\\").replace("\n", "\\n").replace("\r", "\\r").replace("\t", "\\t").replace("\u001b", "\\x1b").replace("\u0018", "\\x18"); }
    PrintWriter pw(File d, String n) throws IOException { return new PrintWriter(new File(d, n), "UTF-8"); }
}
