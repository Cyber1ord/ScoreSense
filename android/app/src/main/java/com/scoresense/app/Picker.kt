package com.scoresense.app

import org.json.JSONArray
import java.util.Random

/** The random picker behind the ProofPick picker widget: n games whose prices multiply to about the total you asked for. */
object Picker {
    data class Leg(
        val sport: String, val d: String, val h: String, val a: String,
        val team: String, val label: String, val odds: Double, val letter: String
    )

    class Result(val legs: List<Leg>, val close: Boolean)

    private const val TOLERANCE = 1.10

    fun parse(arr: JSONArray): List<Leg> {
        val out = ArrayList<Leg>()
        for (i in 0 until arr.length()) {
            val o = arr.optJSONObject(i) ?: continue
            out.add(
                Leg(
                    o.optString("sport"), o.optString("d"), o.optString("h"), o.optString("a"),
                    o.optString("team"), o.optString("label"), o.optDouble("odds", 0.0), o.optString("letter")
                )
            )
        }
        return out
    }

    fun total(legs: List<Leg>): Double {
        var t = 1.0
        for (l in legs) t *= l.odds
        return t
    }

    /** A random set of n games. Among sets within 10% of the target one is chosen at random; if none is that close, the nearest set found. */
    fun pick(pool: List<Leg>, target: Double, n: Int, rnd: Random, tries: Int = 4000): Result? {
        if (n < 1 || target <= 1.0 || pool.size < n) return null
        val idx = IntArray(pool.size) { it }
        val limit = Math.log(TOLERANCE)
        var good: List<Leg>? = null
        var goodCount = 0
        var nearest: List<Leg>? = null
        var nearestErr = Double.MAX_VALUE
        for (t in 0 until tries) {
            for (i in 0 until n) {
                val j = i + rnd.nextInt(pool.size - i)
                val tmp = idx[i]; idx[i] = idx[j]; idx[j] = tmp
            }
            val legs = ArrayList<Leg>(n)
            for (i in 0 until n) legs.add(pool[idx[i]])
            val err = Math.abs(Math.log(total(legs) / target))
            if (err < nearestErr) { nearestErr = err; nearest = legs }
            if (err <= limit) {
                goodCount++
                if (rnd.nextInt(goodCount) == 0) good = legs
            }
        }
        if (good != null) return Result(good, true)
        return if (nearest != null) Result(nearest, false) else null
    }
}
