#!/usr/bin/env python3
# Tests for the visual pass (panel-details item 3,
# founder 2026-12-03 ~05:28 PT: "we can make the panel a
# lot prettier").
#
# LCARS-HEX grammar under the standing visual law, LOOKS
# ONLY — every control, binding, and behavior identical
# in function; no behavior change smuggled in with the
# paint. These tests pin the grammar and the identity:
#
#   - the hex motif exists as ONE shared component
#     (HexMark), seated on the tab rail and in every
#     section label (SectionLabel);
#   - gold #C9A227 marks ONLY live/active/selected: the
#     header hex (live = server running, pre-existing) and
#     the active tab's seat. Section labels are matte by
#     construction (active: false), and no other element
#     in the panel paints gold;
#   - every GroupBox section carries the matte surface
#     (one background per titled section, count parity);
#   - data readouts are mono (the run output, the preview
#     verdict);
#   - behavior identity: the panel's function inventory
#     and Process inventory are pinned — the paint added
#     no function and removed none, and the tab Button's
#     own bindings (text / highlighted / onClicked) are
#     byte-identical to the pre-paint delegate.
#
# The before/after rig renders of every tab + the
# preview window are the ship's visual evidence
# (qml-rig/renders/forma-0.5.3-before-*.png and
# forma-0.5.4-after-*.png, produced by
# tests/qml_tab_render.py and READ before shipping).

import os
import re
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.dirname(HERE)


def _panel():
    with open(os.path.join(PLUGIN, "Panel.qml")) as fh:
        return fh.read()


# The behavior inventory as of v0.5.3 (the pre-paint
# bytes): every function and every Process the panel
# owns. The paint may add neither. v0.5.6's token meter
# is a behavior addition, pinned here at its landing:
# the four meter functions (scheduleEstimate,
# refreshEstimate, onEstimateResult, meterText) and
# estimateProcess join the inventory; nothing else moved.
FUNCTIONS = {
    "applyProposal", "applySettings", "applyUpdate",
    "assembleProposal", "chatAsk", "checkUpdate", "close",
    "closePreview", "ctl", "finishAssembleImage",
    "finishRunImage", "finishRunPreview", "fmtBytes",
    "install", "kernelLines", "loadDoc", "loadHistory",
    "loadThread", "meterText", "onChatEvent", "onDocEvent",
    "onEstimateResult", "open",
    "openPreview", "openPreviewWindow", "openRunsFolder",
    "parseJson",
    "previewVerdictFor", "refreshEstimate", "requestClose",
    "rerunRun",
    "runForma", "runProposal", "saveSetting",
    "scheduleEstimate", "setTab",
    "showResult", "startDoc", "updateGloss", "updateReadout",
    "updateUnknownReason", "verdictLine",
}
PROCESSES = {
    "chatActionProcess", "chatAskProcess",
    "chatThreadProcess", "ctlProcess", "docProcess",
    "estimateProcess",
    "historyProcess", "installProcess", "openFolderProcess",
    "runProcess", "stateProcess", "updateCheckProcess",
    "updateProcess",
}


class VisualGrammarTests(unittest.TestCase):

    def test_hex_mark_is_one_shared_component(self):
        qml = _panel()
        self.assertIn("component HexMark: Canvas", qml)
        self.assertIn("component SectionLabel: RowLayout", qml)
        # The hexagon is drawn, not a glyph: six points.
        self.assertIn("Math.PI / 3 * i", qml)

    def test_gold_only_on_live_and_selected(self):
        qml = _panel()
        # Gold's literal sites, all four lawful: the header
        # hex's live fill and the chat proposal's pending
        # (in-flight) marker — both pre-existing — plus
        # HexMark's two active branches, which only the
        # active tab's seat activates. Nothing else in the
        # panel may paint gold.
        self.assertEqual(qml.count('"#C9A227"'), 4)
        self.assertIn('live ? "#C9A227"', qml)
        self.assertIn('modelData.pending ? "#C9A227"', qml)
        self.assertIn('active ? "#C9A227" : "#232b31"', qml)
        self.assertIn('active ? "#C9A227" : "#46525b"', qml)
        # Section labels are matte by construction.
        self.assertIn("HexMark { active: false }", qml)
        # The one gold seat on the rail is bound to the
        # active tab — selected, the state gold may mark.
        self.assertIn(
            "active: root.activeTab === modelData.tabId", qml)

    def test_every_section_carries_the_matte_surface(self):
        qml = _panel()
        titles = re.findall(r'^\s{8,}title: "(.+)"$', qml,
                            flags=re.M)
        labels = re.findall(
            r'label: SectionLabel \{ text: "(.+)" \}', qml)
        surfaces = qml.count(
            'background: Rectangle { color: "#12181d"')
        self.assertGreaterEqual(len(titles), 18)
        # One painted label and one matte surface per
        # titled section, naming the same sections.
        self.assertEqual(labels, titles)
        self.assertEqual(surfaces, len(titles))
        self.assertIn('border.color: "#2a3238"', qml)

    def test_tab_button_bindings_unchanged(self):
        qml = _panel()
        # The delegate gained a sibling ornament; the Button
        # itself is the pre-paint control, byte for byte.
        self.assertIn("text: modelData.label", qml)
        self.assertIn(
            "highlighted: root.activeTab === modelData.tabId",
            qml)
        self.assertIn("onClicked: root.setTab(modelData.tabId)",
                      qml)

    def test_data_readouts_are_mono(self):
        qml = _panel()
        # The run output TextEdit and the preview verdict:
        # font.family monospace rides both.
        self.assertGreaterEqual(
            qml.count('font.family: "monospace"'), 4)

    def test_behavior_inventory_unchanged(self):
        qml = _panel()
        functions = set(re.findall(
            r'^\s*function ([A-Za-z]+)\(', qml, flags=re.M))
        self.assertEqual(functions, FUNCTIONS)
        processes = set(re.findall(
            r'id: ([A-Za-z]+Process)\b', qml))
        self.assertEqual(processes, PROCESSES)


if __name__ == "__main__":
    unittest.main()
