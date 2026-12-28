// 普通の解析の後に、an.py starts が見つけた関数の始まりのうち、どの関数にも入っていない物だけを足す。
// Ghidra だけだと、表からしか呼ばれない関数（毎フレームの処理など）が抜ける。解析の前に足すと、正しい関数が途中で切れる
import ghidra.app.script.GhidraScript;import ghidra.program.model.address.Address;import java.nio.file.*;import java.util.*;
public class Seed extends GhidraScript{public void run()throws Exception{int n=0;
 List<Address> l=new ArrayList<>();for(String s:Files.readAllLines(Paths.get(getScriptArgs()[0])))l.add(toAddr(Long.parseLong(s,16)));
 for(Address a:l){if(getFunctionContaining(a)!=null)continue;
  if(getInstructionAt(a)==null){if(getInstructionContaining(a)!=null)continue;disassemble(a);}
  if(getInstructionAt(a)!=null&&createFunction(a,null)!=null)n++;}
 println("SEEDED "+n+" / "+l.size());analyzeChanges(currentProgram);}}
