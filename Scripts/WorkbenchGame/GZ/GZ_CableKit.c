#ifdef WORKBENCH
//! Powerlines by hand (kit "Cable" of the GZ tool): click every waypoint on the rock, then string the cable through them.
//! Nothing is routed, added, moved or merged: one ring on a pin per click, the cable hangs between them.
//!   Left click      add a waypoint
//!   Space / Enter   string the cable
//!   T               re-string the run of the selection through the current ring positions (the rings are the anchors)
//!   Backspace       take back the last waypoint; with none set, delete the run of the selected cable, ring or pin
//!   Esc             drop all waypoints
//! A span drawn red dips under the head clearance or meets rock. It is a warning only.
class GZ_CableKit : GZ_KitBase
{
	protected static const string RUN_PREFIX = "path";		// entities: GZW_path<n>_..., so "Delete all cave wires" takes them too
	protected static const int COL_OK = 0xFFFFFFFF;
	protected static const int COL_BAD = 0xFFFF3030;
	protected static const int COL_POINT = 0xFF30E0FF;

	protected ref GZ_CaveWireCfg m_Cfg = new GZ_CaveWireCfg();	// own settings: the wire plugin's are left alone
	protected float m_fKeep = 2.0;								// head clearance, m
	protected float m_fOffset = 0.12;							// the ring sits this far off the clicked rock, m

	protected ref array<vector> m_aPoints = {};
	protected ref array<ref array<vector>> m_aSpans = {};		// cable points of span i (waypoint i to i + 1)
	protected ref array<bool> m_aSpanOk = {};
	protected ref array<vector> m_aCursorSpan = {};
	protected vector m_vCursor;
	protected bool m_bCursor;
	protected bool m_bCursorOk;

	protected ref SCR_DebugShapeManager m_Shapes = new SCR_DebugShapeManager();
	protected ref DebugTextScreenSpace m_Hud;
	protected string m_sNote;

	//------------------------------------------------------------------------------------------------
	//! The settings live in the GZ tool: copy them over
	void Take(GZ_Tool tool)
	{
		m_fKeep = Math.Clamp(tool.m_fCableHeadClear, 0, 4.0);
		m_fOffset = Math.Clamp(tool.m_fCableRingOffset, 0.05, 0.5);
		m_Cfg.m_fSagRatio = Math.Clamp(tool.m_fCableSag, 0, 0.25);
		m_Cfg.m_fPinEmbed = Math.Clamp(tool.m_fCablePinEmbed, 0, 0.15);
	}

	//------------------------------------------------------------------------------------------------
	override void OnActivate()
	{
		Reset();
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		GZ_TunnelPlayHook.s_OnPlay.Insert(HideForPlay);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDeActivate()
	{
		GZ_TunnelPlayHook.s_OnPlay.Remove(HideForPlay);
		Reset();
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
	override void OnBeforeUnloadWorld()
	{
		Reset();
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
	protected void HideForPlay()
	{
		m_bCursor = false;
		m_Shapes.Clear();
		m_Hud = null;
	}

	//------------------------------------------------------------------------------------------------
	protected void Reset()
	{
		m_aPoints.Clear();
		m_aSpans.Clear();
		m_aSpanOk.Clear();
		m_aCursorSpan.Clear();
		m_bCursor = false;
		m_sNote = "";
	}

	//------------------------------------------------------------------------------------------------
	//! Where the cursor meets rock, moved off the face by the ring offset
	protected bool Pick(float x, float y, out vector point)
	{
		vector start, end, dir;
		m_API.TraceWorldPos(x, y, TraceFlags.WORLD, start, end, dir);
		dir.Normalize();

		TraceParam trace = new TraceParam();
		trace.Start = start;
		trace.End = start + dir * 200;
		trace.Flags = TraceFlags.ENTS | TraceFlags.WORLD;
		float f = m_API.GetWorld().TraceMove(trace, null);
		if (f >= 1)
			return false;

		vector normal = trace.TraceNorm;
		if (vector.Dot(normal, dir) > 0)
			normal = normal * -1.0;

		point = start + dir * (200 * f) + normal * m_fOffset;
		return true;
	}

	//------------------------------------------------------------------------------------------------
	override void OnMouseMoveEvent(float x, float y)
	{
		vector point;
		bool hit = Pick(x, y, point);
		// the clearance test casts many rays: only again when the cursor has really moved
		if (hit && m_bCursor && vector.Distance(point, m_vCursor) < 0.1)
			return;

		m_bCursor = hit;
		m_aCursorSpan.Clear();
		if (hit)
		{
			m_vCursor = point;
			if (!m_aPoints.IsEmpty())
			{
				GZ_CaveWire wire = new GZ_CaveWire(m_API, m_Cfg);
				m_bCursorOk = wire.PreviewSpan(m_aPoints[m_aPoints.Count() - 1], point, m_fKeep, m_aCursorSpan);
			}
		}

		Redraw();
	}

	//------------------------------------------------------------------------------------------------
	override void OnMousePressEvent(float x, float y, WETMouseButtonFlag buttons)
	{
		int flags = buttons;
		if ((flags & 1) == 0)
			return;

		vector point;
		if (!Pick(x, y, point))
		{
			m_sNote = "no rock under the cursor";
			Redraw();
			return;
		}

		if (!m_aPoints.IsEmpty())
		{
			vector last = m_aPoints[m_aPoints.Count() - 1];
			if (vector.Distance(last, point) < 0.15)
				return;

			array<vector> pts = {};
			GZ_CaveWire wire = new GZ_CaveWire(m_API, m_Cfg);
			bool ok = wire.PreviewSpan(last, point, m_fKeep, pts);
			m_aSpans.Insert(pts);
			m_aSpanOk.Insert(ok);
		}

		m_aPoints.Insert(point);
		m_aCursorSpan.Clear();
		m_sNote = "";
		Redraw();
	}

	//------------------------------------------------------------------------------------------------
	override void OnKeyPressEvent(KeyCode key, bool isAutoRepeat)
	{
		if (isAutoRepeat)
			return;

		if (key == KeyCode.KC_SPACE || key == KeyCode.KC_RETURN)
			StringCable();
		else if (key == KeyCode.KC_T)
			ReStringSelectedRun();
		else if (key == KeyCode.KC_BACK)
			Back();
		else if (key == KeyCode.KC_ESCAPE)
			Reset();
		else
			return;

		Redraw();
	}

	//------------------------------------------------------------------------------------------------
	//! First run number no entity in the world uses
	protected string FreeRunName(GZ_CaveWire wire)
	{
		array<IEntitySource> wires = {};
		wire.ScanWires(wires);
		for (int n = 1; n < 100000; n++)
		{
			string owner = RUN_PREFIX + n.ToString();
			string start = GZ_CaveWire.NAME_PREFIX + owner + "_";
			bool used = false;
			foreach (IEntitySource src : wires)
			{
				if (src.GetName().IndexOf(start) == 0)
				{
					used = true;
					break;
				}
			}

			if (!used)
				return owner;
		}

		return RUN_PREFIX + System.GetTickCount().ToString();
	}

	//------------------------------------------------------------------------------------------------
	protected void StringCable()
	{
		if (m_aPoints.Count() < 2)
		{
			m_sNote = "set at least two waypoints";
			return;
		}

		GZ_CaveWire wire = new GZ_CaveWire(m_API, m_Cfg);
		string owner = FreeRunName(wire);
		int made = wire.StringRun(m_aPoints, owner, m_API.GetCurrentEntityLayerId(), m_fKeep);
		GZ_CaveWire.Log(string.Format("cable kit: %1, %2 waypoints, %3 cables", owner, m_aPoints.Count(), made));
		Reset();
		m_sNote = "strung " + owner;
	}

	//------------------------------------------------------------------------------------------------
	//! T: the rings are the anchors. Re-strings the run the selection belongs to through the rings'
	//! current positions: the whole run is deleted and strung again under the same name in ONE editor
	//! action, so a single undo restores it. The old pin positions are ignored, new pins are computed
	//! from wherever the rings now hang.
	protected void ReStringSelectedRun()
	{
		if (m_API.GetSelectedEntitiesCount() == 0)
		{
			m_sNote = "select a cable, ring or pin of the run";
			return;
		}

		IEntitySource src = m_API.GetSelectedEntity(0);
		string name = src.GetName();
		string start = GZ_CaveWire.NAME_PREFIX + RUN_PREFIX;
		int cut = -1;
		if (name.IndexOf(start) == 0)
			cut = name.IndexOfFrom(start.Length(), "_");

		if (cut < 0)
		{
			m_sNote = "the selection is not a hand-laid cable";
			return;
		}

		int skip = GZ_CaveWire.NAME_PREFIX.Length();
		string owner = name.Substring(skip, cut - skip);

		GZ_CaveWire wire = new GZ_CaveWire(m_API, m_Cfg);
		array<IEntitySource> wires = {};
		wire.ScanWires(wires);

		// collect the run: cables, rings and pins (kill), and the rings in waypoint order (idxs/pts)
		string own = GZ_CaveWire.NAME_PREFIX + owner + "_";
		string ringStart = GZ_CaveWire.NAME_PREFIX + owner + "_0h";
		array<IEntitySource> kill = {};
		array<int> idxs = {};
		array<vector> pts = {};
		foreach (IEntitySource w : wires)
		{
			string n = w.GetName();
			if (!n.Contains(own))
				continue;

			kill.Insert(w);
			if (n.IndexOf(ringStart) != 0)
				continue;

			int i = n.Substring(ringStart.Length(), n.Length() - ringStart.Length()).ToInt();
			IEntity ent = m_API.SourceToEntity(w);
			if (!ent)
				continue;

			idxs.Insert(i);
			pts.Insert(ent.GetOrigin());
			int j = idxs.Count() - 1;			// keep the waypoints in index order, gaps allowed
			while (j > 0 && idxs[j - 1] > idxs[j])
			{
				int ti = idxs[j - 1];
				idxs[j - 1] = idxs[j];
				idxs[j] = ti;
				vector tv = pts[j - 1];
				pts[j - 1] = pts[j];
				pts[j] = tv;
				j--;
			}
		}

		if (pts.Count() < 2)
		{
			m_sNote = "the run has fewer than two rings";
			return;
		}

		m_API.ClearEntitySelection();
		m_API.BeginEntityAction("GZ cable kit: re-string");
		foreach (IEntitySource k : kill)
			m_API.DeleteEntity(k);

		int made = wire.StringRun(pts, owner, m_API.GetCurrentEntityLayerId(), m_fKeep);
		m_API.EndEntityAction();
		GZ_CaveWire.Log(string.Format("cable kit: re-strung %1 through %2 rings (deleted %3, made %4 cables)", owner, pts.Count(), kill.Count(), made));
		m_sNote = "re-strung " + owner + " (" + pts.Count().ToString() + " rings, " + made.ToString() + " cables)";
	}

	//------------------------------------------------------------------------------------------------
	protected void Back()
	{
		int count = m_aPoints.Count();
		if (count > 0)
		{
			m_aPoints.RemoveOrdered(count - 1);
			if (!m_aSpans.IsEmpty())
			{
				m_aSpans.RemoveOrdered(m_aSpans.Count() - 1);
				m_aSpanOk.RemoveOrdered(m_aSpanOk.Count() - 1);
			}

			m_aCursorSpan.Clear();
			m_bCursor = false;
			return;
		}

		DeleteSelectedRun();
	}

	//------------------------------------------------------------------------------------------------
	//! Deletes the hand-laid run the selected entity belongs to (cable, ring or pin)
	protected void DeleteSelectedRun()
	{
		if (m_API.GetSelectedEntitiesCount() == 0)
		{
			m_sNote = "select a cable to delete its run";
			return;
		}

		IEntitySource src = m_API.GetSelectedEntity(0);
		string name = src.GetName();
		string start = GZ_CaveWire.NAME_PREFIX + RUN_PREFIX;
		int cut = -1;
		if (name.IndexOf(start) == 0)
			cut = name.IndexOfFrom(start.Length(), "_");

		if (cut < 0)
		{
			m_sNote = "the selection is not a hand-laid cable";
			return;
		}

		int skip = GZ_CaveWire.NAME_PREFIX.Length();
		string owner = name.Substring(skip, cut - skip);
		m_API.ClearEntitySelection();
		GZ_CaveWire wire = new GZ_CaveWire(m_API, m_Cfg);
		int gone = wire.DeleteOwned(owner);
		m_sNote = "deleted " + owner + " (" + gone.ToString() + " entities)";
	}

	//------------------------------------------------------------------------------------------------
	protected void DrawCable(notnull array<vector> pts, int colour, ShapeFlags flags)
	{
		for (int i = 0; i < pts.Count() - 1; i++)
			m_Shapes.AddLine(pts[i], pts[i + 1], colour, flags);
	}

	//------------------------------------------------------------------------------------------------
	protected void Redraw()
	{
		m_Shapes.Clear();
		ShapeFlags flags = ShapeFlags.NOOUTLINE | ShapeFlags.NOZBUFFER;
		foreach (vector point : m_aPoints)
			m_Shapes.AddSphere(point, 0.07, COL_POINT, flags);

		foreach (int i, array<vector> span : m_aSpans)
		{
			int colour = COL_OK;
			if (!m_aSpanOk[i])
				colour = COL_BAD;

			DrawCable(span, colour, flags);
		}

		if (m_bCursor)
		{
			m_Shapes.AddSphere(m_vCursor, 0.05, COL_POINT, flags);
			int ahead = COL_OK;
			if (!m_bCursorOk)
				ahead = COL_BAD;

			DrawCable(m_aCursorSpan, ahead, flags);
		}

		string text = "CABLE   click: waypoint (" + m_aPoints.Count().ToString() + ")   Space: string   T: re-string selected run   Backspace: undo / delete selected run   Esc: cancel   End: next kit";
		if (m_sNote != "")
			text = text + "   |   " + m_sNote;

		BaseWorld world = m_API.GetWorld();
		if (!world)
			return;

		m_Hud = DebugTextScreenSpace.Create(world, text, DebugTextFlags.FACE_CAMERA, 20, 62, 13, 0xFFFFFFFF, 0xE61B1F27);
	}
}
#endif
