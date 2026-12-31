package com.signapse.drive.intent

import java.io.File
import android.os.Debug

fun main(args: Array<String>) {
    fun parameter(label: String, text: String) = Slots.infer(label, tokenize(text)).parameter
    check(parameter("SET_VOLUME","âm lượng 101") == null)
    check(parameter("SET_BRIGHTNESS","độ sáng bốn mươi lăm") == "45")
    check(parameter("SEEK","tua lùi 18 giây") == "-18s")
    check(parameter("NAVIGATE","chỉ đường tới đà nẵng") == "đà nẵng")
    val dir = File(args.single())
    val cases = File(dir,"cases.csv").readLines().map { it.split(",") }
    val report = File(dir,"android.csv")
    report.printWriter().use { out ->
        out.println("version,split,text,expected,raw,gap,decision,reason,expected_slot,slot")
        for (v in 1..2) {
            val start = System.nanoTime()
            val model = IntentVi(File(dir,"v$v"))
            val ms = (System.nanoTime()-start)/1e6
            for (row in cases) {
                val words = tokenize(row[2])
                val raw = model.classify(words)
                check(raw.label == row[3+v]) { row[2] }
                val decision = if (v==2) Policy.decide(words,raw,model.threshold)
                    else Decision(null,null,"raw_only")
                out.println(listOf(v,row[0],row[2],row[1],raw.label,raw.gap,decision.label?:"-",
                    decision.reason,row[3],decision.parameter?:"-").joinToString(","))
            }
            val test = cases.filter { it.first()=="test" }
            val times = LongArray(10*test.size)
            for (i in times.indices) {
                val t = System.nanoTime()
                val words = tokenize(test[i%test.size][2])
                val raw = model.classify(words)
                if (v==2) Policy.decide(words,raw,model.threshold)
                times[i] = System.nanoTime()-t
            }
            times.sort()
            println("v$v,$ms,${times[times.size/2]/1000.0},${times[times.size*95/100]/1000.0},${Debug.getPss()},${cases.size}")
        }
    }
}
