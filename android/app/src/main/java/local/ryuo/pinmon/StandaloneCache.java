package local.ryuo.pinmon;
import android.content.Context;
import android.os.SystemClock;
import android.util.Log;
import org.json.*;
import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.util.concurrent.atomic.AtomicBoolean;

/** A single bounded, hash-checked companion in app-private writable storage. */
final class StandaloneCache {
 private final File file;
 private final AtomicBoolean busy=new AtomicBoolean();
 private volatile String verified;
 private long retry;
 StandaloneCache(Context context){file=new File(context.getFilesDir(),"standby.webm");}
 File file(){return verified==null?null:file;}
 void ensure(JSONObject spec,int port){
  try{
   String sha=spec.getString("sha256"),path=spec.getString("url");long bytes=spec.getLong("bytes");
   if(!sha.matches("[a-f0-9]{64}")||!path.equals("/api/backgrounds/"+sha+".webm")||bytes<1||bytes>8388608||port<1024||port>65535||port==8765||sha.equals(verified)||SystemClock.elapsedRealtime()<retry||!busy.compareAndSet(false,true))return;
   new Thread(()->download(sha,path,bytes,port),"RyuoCompanion").start();
  }catch(Exception ignored){}
 }
 private static String digest(File file)throws Exception{MessageDigest d=MessageDigest.getInstance("SHA-256");try(InputStream in=new FileInputStream(file)){byte[] buffer=new byte[16384];int n;while((n=in.read(buffer))!=-1)d.update(buffer,0,n);}StringBuilder out=new StringBuilder();for(byte b:d.digest())out.append(String.format("%02x",b&255));return out.toString();}
 private void download(String sha,String path,long size,int port){
  File temporary=new File(file.getParentFile(),"standby.download");HttpURLConnection connection=null;
  try{
   if(file.isFile()&&file.length()==size&&digest(file).equals(sha)){verified=sha;return;}
   connection=(HttpURLConnection)new URL("http://127.0.0.1:"+port+path).openConnection();connection.setConnectTimeout(1000);connection.setReadTimeout(2000);connection.setInstanceFollowRedirects(false);connection.setUseCaches(false);
   if(connection.getResponseCode()!=200||connection.getContentLengthLong()!=size)throw new IOException("Companion unavailable");
   long total=0,started=SystemClock.elapsedRealtime();try(InputStream in=connection.getInputStream();FileOutputStream out=new FileOutputStream(temporary)){byte[] buffer=new byte[16384];int n;while((n=in.read(buffer))!=-1){total+=n;if(total>size||SystemClock.elapsedRealtime()-started>20000)throw new IOException("Companion bounds");out.write(buffer,0,n);}out.getFD().sync();}
   if(total!=size||!digest(temporary).equals(sha)||!temporary.renameTo(file))throw new IOException("Companion integrity");verified=sha;
  }catch(Exception e){retry=SystemClock.elapsedRealtime()+30000;Log.w("RyuoStandby","Companion unavailable; local clock remains available");}
  finally{if(connection!=null)connection.disconnect();temporary.delete();busy.set(false);}
 }
 // Previously downloaded content is only adopted against its stored hash.
 void restore(String sha){if(sha==null||!sha.matches("[a-f0-9]{64}")||!file.isFile()||file.length()>8388608)return;new Thread(()->{try{if(digest(file).equals(sha))verified=sha;}catch(Exception ignored){}},"RyuoCompanionRestore").start();}
 String hash(){return verified;}
}
