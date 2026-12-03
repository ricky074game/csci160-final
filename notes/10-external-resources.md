# 10 - External resources (free, stable, matching Mano's notation)

All of these open in the study browser (`study view <url>`). The course slides and quizzes link no outside sites, so
these were picked for stability and for agreeing with Mano. **Where a site differs from Mano or from this lecturer,
trust the notes and the `study` engines**; the "Caveat" column says where.

## Reading and video lessons

| Link | Use it for | Caveat |
|---|---|---|
| https://www.allaboutcircuits.com/textbook/digital/ | Free textbook (Vol. IV, Digital): number systems, Boolean algebra, gates, Karnaugh maps, combinational and sequential circuits. Good second explanation of each Mano chapter. | Uses an overbar for NOT, not the prime x′. Check which variables it puts on the K-map rows before comparing cell numbers with Mano's layout. |
| https://www.nesoacademy.org/ | Neso Academy "Digital Electronics" video course: short videos on 1's/2's complement, canonical SOP/POS, K-maps with don't-cares, adders, MUX implementation, flip-flops. Best for the weak spots (minterms/maxterms, K-map reading). | Some videos write ΠM(…) and some Π(…): same meaning. |
| https://www.youtube.com/@nesoacademy | The same Neso lessons on YouTube (search "Neso minterms maxterms", "Neso K-map", "Neso multiplexer implementation"). | Search inside the channel; playlist names change over time. |

## Simulators (draw a circuit, toggle inputs, watch the outputs)

| Link | Use it for | Caveat |
|---|---|---|
| https://circuitverse.org/simulator | Browser logic simulator: build the Quiz 4/5 circuits, half/full adders, a 4x1 MUX, D flip-flops; its timing-diagram panel shows waveforms (practice for the weak spot "draw the timing diagram"). | MUX select bit numbering may differ from Mano: check which select line is the MSB. |
| https://circuitverse.org/ | Example projects and the CircuitVerse "Learn" pages on combinational/sequential logic. | Community projects vary in quality. |
| https://www.falstad.com/circuit/ | Falstad circuit simulator. Its Circuits menu has ready-made combinational and sequential logic examples (adders, latches, flip-flops); good for seeing propagation and clock edges. | Shows analog/electrical detail you do not need; ignore the voltages. |

## Reference articles (Wikipedia)

| Link | Use it for | Caveat |
|---|---|---|
| https://en.wikipedia.org/wiki/Karnaugh_map | Map layouts, wraparound, don't-cares, POS by grouping 0's. | Its examples may place the variables differently from Mano Fig 3.8; on the exam use the Mano layout (rows wx, columns yz, both 00 01 11 10). |
| https://en.wikipedia.org/wiki/Two%27s_complement | 2's-complement encoding, the range −2ⁿ⁻¹ … 2ⁿ⁻¹ − 1, sign extension, overflow. | The lecturer also accepted ±(2ⁿ⁻¹ − 1) for "signed range" (file 02). |
| https://en.wikipedia.org/wiki/Gray_code | Reflected binary Gray code, why only one bit changes (Mano Table 1.6). | |
| https://en.wikipedia.org/wiki/Canonical_normal_form | Minterms, maxterms, Σ/Π notation. | Same priming rule as Mano: minterm primes the 0 bits, maxterm primes the 1 bits. |
| https://en.wikipedia.org/wiki/Binary-coded_decimal | BCD and the six unused codes. | |
| https://en.wikipedia.org/wiki/Excess-3 | Excess-3 code (digit + 3), self-complementing. | |
| https://en.wikipedia.org/wiki/Parity_bit | Even/odd parity. | On the quiz the parity bit is the MSB of the 8-bit code. |
| https://en.wikipedia.org/wiki/Adder_(electronics) | Half adder, full adder, ripple-carry, carry lookahead. | |
| https://en.wikipedia.org/wiki/Multiplexer | MUX function and implementing functions with a MUX. | Mano's recipe (file 08) is the one to use on the exam. |
| https://en.wikipedia.org/wiki/Flip-flop_(electronics) | SR/D/JK/T latches and flip-flops, characteristic tables, edge triggering. | |
| https://en.wikipedia.org/wiki/Seven-segment_display | Segment names a-g (file 08). | Some displays draw 6, 7 and 9 with fewer segments; state your assumption. |

## Suggested use, by weak spot

| Weak spot (worst first) | Read / watch | Then do |
|---|---|---|
| Minterms vs maxterms (Σ/Π) | Neso "minterms and maxterms", Wikipedia Canonical normal form | `notes/05` drills D1-D6, then `/practice` (canonical forms) |
| Drawing timing diagrams | CircuitVerse timing-diagram panel on the Quiz 3/4 circuits | `notes/04` section 4, `/draw` timing |
| 2's-complement encoding | Wikipedia Two's complement | `notes/02` section 3.3 |
| Ascending order, 0/1 | (no outside resource needed) | `notes/04` section 3 |
| Reading K-map groups | Neso K-map videos, Wikipedia Karnaugh map | `notes/06` section 2.4 drill table |
