package com.auramachina.data.text

import android.content.Context
import java.io.BufferedReader
import java.io.InputStreamReader

class BertTokenizer(context: Context, vocabAssetPath: String = "models/vocab.txt") {
    private val vocab: Map<String, Int>

    init {
        val tempVocab = mutableMapOf<String, Int>()
        context.assets.open(vocabAssetPath).use { inputStream ->
            BufferedReader(InputStreamReader(inputStream)).use { reader ->
                var index = 0
                var line: String? = reader.readLine()
                while (line != null) {
                    tempVocab[line.trim()] = index
                    index++
                    line = reader.readLine()
                }
            }
        }
        vocab = tempVocab
    }

    fun tokenize(text: String, maxSeqLen: Int = 128): IntArray {
        val result = IntArray(maxSeqLen)
        result[0] = vocab["[CLS]"] ?: 101

        val cleanedText = splitPunctuation(text)
        val words = cleanedText.lowercase().split(Regex("\\s+")).filter { it.isNotEmpty() }
        var tokenIndex = 1

        for (word in words) {
            val subTokens = wordPieceTokenize(word)
            for (subToken in subTokens) {
                if (tokenIndex >= maxSeqLen - 1) break
                result[tokenIndex++] = vocab[subToken] ?: (vocab["[UNK]"] ?: 100)
            }
            if (tokenIndex >= maxSeqLen - 1) break
        }

        if (tokenIndex < maxSeqLen) {
            result[tokenIndex] = vocab["[SEP]"] ?: 102
        } else {
            result[maxSeqLen - 1] = vocab["[SEP]"] ?: 102
        }

        return result
    }

    private fun splitPunctuation(text: String): String {
        val builder = StringBuilder()
        for (char in text) {
            if (isPunctuation(char)) {
                builder.append(" ").append(char).append(" ")
            } else {
                builder.append(char)
            }
        }
        return builder.toString()
    }

    private fun isPunctuation(char: Char): Boolean {
        val type = Character.getType(char).toByte()
        return type == Character.CONNECTOR_PUNCTUATION ||
                type == Character.DASH_PUNCTUATION ||
                type == Character.START_PUNCTUATION ||
                type == Character.END_PUNCTUATION ||
                type == Character.INITIAL_QUOTE_PUNCTUATION ||
                type == Character.FINAL_QUOTE_PUNCTUATION ||
                type == Character.OTHER_PUNCTUATION ||
                (char in "!\"#$%&'()*+,-./:;<=>?@[\\]^_`{|}~")
    }

    private fun wordPieceTokenize(word: String): List<String> {
        val tokens = mutableListOf<String>()
        var start = 0
        val len = word.length
        while (start < len) {
            var end = len
            var curSubstr = ""
            while (start < end) {
                var substr = word.substring(start, end)
                if (start > 0) {
                    substr = "##$substr"
                }
                if (vocab.containsKey(substr)) {
                    curSubstr = substr
                    break
                }
                end--
            }
            if (curSubstr.isEmpty()) {
                tokens.add("[UNK]")
                break
            }
            tokens.add(curSubstr)
            start = end
        }
        return tokens
    }
}
