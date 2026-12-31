package com.signapse.drive.intent

import android.os.Debug
import android.os.Process
import java.io.File
import kotlin.random.Random

private fun settledPss(): Long {
    System.gc()
    Thread.sleep(100)
    return Debug.getPss()
}

fun main(args: Array<String>) {
    val dir = File(args[0])
    val mode = args[1]
    val round = args[2].toInt()
    val rows = File(dir,"cases.csv").readLines().map { it.split(",") }
    val commands = rows.filter { it.first() in listOf("test","fresh","holdout","confirm") }
        .map { it[2] }.shuffled(Random(147 + round))
    check(rows.size == 845 && commands.size == 512)
    val base = settledPss()
    val start = System.nanoTime()
    val cascade = if (mode=="cascade") Cascade(dir) else null
    val hybrid = if (mode=="hybrid") IntentV3(dir) else null
    fun predict(x: String) = cascade?.evaluate(x) ?: hybrid!!.evaluate(x)
    val load = (System.nanoTime()-start)/1e6
    val loaded = settledPss()

    // Record actual cold routing, including the lazy load on first fallback.
    var firstBoth = -1.0
    val first = System.nanoTime()
    predict("mở nhạc")
    val initial = (System.nanoTime()-first)/1e6
    val out = File(dir,"$mode.csv")
    val results = ArrayList<String>()
    for (row in rows) {
        val before=System.nanoTime()
        val (c,d) = predict(row[2])
        val ms = (System.nanoTime()-before)/1e6
        val route=cascade?.route ?: "both"
        if (firstBoth<0 && route=="both") firstBoth=ms
        results.add(listOf(row[0],row[1],row[2],row[3],c.label,d.label?:"-",d.parameter?:"-",d.reason,route).joinToString(","))
    }
    if (round==0) out.writeText("split,expected,text,slot,prediction,decision,parameter,reason,route\n"+results.joinToString("\n")+"\n")
    else check(out.readLines().drop(1)==results)
    results.clear()
    check(firstBoth>=0)
    repeat(6) { commands.forEach { predict(it) } }
    val times = LongArray(commands.size*12)
    val before = settledPss()
    val proc = Process.getElapsedCpuTime()
    val thread = Debug.threadCpuTimeNanos()
    for (i in times.indices) {
        val text = commands[i%commands.size]
        val t = System.nanoTime()
        predict(text)
        times[i] = System.nanoTime()-t
    }
    val cpuUs = (Debug.threadCpuTimeNanos()-thread)/1000.0/times.size
    val procUs = (Process.getElapsedCpuTime()-proc)*1000.0/times.size
    val active = Debug.getPss()
    val after = settledPss()
    val peak = File("/proc/self/status").readLines().first { it.startsWith("VmHWM:") }
        .substringAfter(":").trim().substringBefore(" ")
    times.sort()
    fun percentile(p: Int) = times[(times.size*p-1)/100]/1000.0
    println(listOf(mode,round,times.size,load,initial,if(mode=="cascade")firstBoth else 0.0,
        percentile(50),percentile(95),percentile(99),cpuUs,procUs,base,loaded,before,active,after,peak).joinToString(","))
}
