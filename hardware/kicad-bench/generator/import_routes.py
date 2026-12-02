# After freerouting: pull its .ses into the board, then pour GND on both sides and save. Run with KiCad's python.
# The pour is added here, not in gen_pcb.py: a plane in the .dsn makes freerouting treat every GND pin as already
# connected, and the traces then cut the pour into islands.
import sys, pcbnew
pcb, ses = sys.argv[1], sys.argv[2]
b = pcbnew.LoadBoard(pcb)
assert pcbnew.ImportSpecctraSES(b, ses), "SES import failed"
# ponytail: freerouting leaves a few short dead-end stubs (DRC warnings). A naive dangling-end trim cut real
# connections (6 unconnected), so they stay; delete them by hand in KiCad if they bother anyone.
bb = b.GetBoardEdgesBoundingBox()
for layer in (pcbnew.F_Cu, pcbnew.B_Cu):
    z = pcbnew.ZONE(b); z.SetLayer(layer); z.SetNet(b.FindNet("GND")); z.SetLocalClearance(pcbnew.FromMM(0.4))
    z.SetMinThickness(pcbnew.FromMM(0.25)); z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL)
    z.SetThermalReliefSpokeWidth(pcbnew.FromMM(0.5)); z.SetThermalReliefGap(pcbnew.FromMM(0.4))
    o = z.Outline(); o.NewOutline()
    for x, y in ((bb.GetLeft(), bb.GetTop()), (bb.GetRight(), bb.GetTop()), (bb.GetRight(), bb.GetBottom()), (bb.GetLeft(), bb.GetBottom())):
        o.Append(x, y)
    b.Add(z)
pcbnew.ZONE_FILLER(b).Fill(b.Zones())
pcbnew.SaveBoard(pcb, b)
print("tracks", len(b.GetTracks()))
