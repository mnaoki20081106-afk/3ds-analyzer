import ghidra.app.script.GhidraScript;import ghidra.app.decompiler.parallel.*;import ghidra.app.decompiler.*;import ghidra.program.model.listing.*;import java.io.*;import java.util.*;
public class Dump extends GhidraScript{public void run()throws Exception{
 String out=getScriptArgs()[0];final Map<Long,String> m=Collections.synchronizedMap(new TreeMap<>());
 DecompileOptions o=new DecompileOptions();
 DecompilerCallback<Void> cb=new DecompilerCallback<Void>(currentProgram,d->{d.setOptions(o);d.toggleSyntaxTree(false);}){public Void process(DecompileResults r,ghidra.util.task.TaskMonitor t){
  Function f=r.getFunction();String c=r.getDecompiledFunction()==null?"/* failed */":r.getDecompiledFunction().getC();m.put(f.getEntryPoint().getOffset(),"// ==== "+f.getEntryPoint()+"\n"+c);return null;}};
 cb.setTimeout(40);
 List<Function> l=new ArrayList<>();for(Function f:currentProgram.getFunctionManager().getFunctions(true))l.add(f);
 ParallelDecompiler.decompileFunctions(cb,l,monitor);cb.dispose();
 try(PrintWriter w=new PrintWriter(out,"UTF-8")){w.println("// starts 済み");for(String s:m.values())w.println(s);}println("DUMPED "+m.size());}}
