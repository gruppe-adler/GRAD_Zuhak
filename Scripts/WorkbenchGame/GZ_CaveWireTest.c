#ifdef WORKBENCH
//! THROWAWAY TEST (cave electricity, 2026-12-20): places one installed cave piece high above the map, casts rays up from
//! its floor to find the ceiling (hit position, normal, collider), creates ONE vanilla PowerlineEntity wire between two
//! ceiling points about 4 m apart, reads its Cables back, then deletes the wire and the piece. Nothing is saved.
//! All log lines start with GZ_CaveWireTest. Results also go to $profile:GZ_CaveWireTest.txt.
[WorkbenchPluginAttribute(name: "GZ Cave Wire Test", description: "Throwaway: ceiling ray + one wire in a cave piece, deleted afterwards", wbModules: {"WorldEditor"}, awesomeFontCode: 0xF0E7)]
class GZ_CaveWireTestPlugin : WorldEditorPlugin
{
	protected static const ResourceName PIECE = "{30C492ECC519B39E}Prefabs/Tunnels/Caves/Shells/Cave_Shell_Hall_Lake.et";
	protected static const ResourceName WIRE = "{613763D114E7CD1C}Prefabs/WEGenerators/Powerline/Powerline.et";
	protected static const ResourceName WIRE_MATERIAL = "{836210B285A81785}Assets/Structures/Infrastructure/Power/Powerlines/data/default_powerline_wire.emat";
	protected static const string OUT_FILE = "$profile:GZ_CaveWireTest.txt";
	protected static const vector PLACE_AT = "2048 700 2048";
	protected static const float REACH = 40;
	protected static const float GRID = 2;

	//! renamed from m_bKeep: Workbench had stored the old value 0 for that name, so the new default 1 was never used
	[Attribute("1", desc: "Keep the piece and the wires in the world so they can be looked at (they are selected after the run: press F in the viewport to fly to them). Use 'Delete kept test entities' afterwards.")]
	protected bool m_bKeepWires;

	protected static ref array<IEntitySource> s_aKept = {};
	protected static BaseWorld s_KeptWorld;
	protected ref array<IEntity> m_aParts = {};
	protected BaseWorld m_World;
	protected ref FileHandle m_File;

	//------------------------------------------------------------------------------------------------
	protected void Line(string text)
	{
		string full = "GZ_CaveWireTest " + text;
		Print(full);
		if (m_File)
			m_File.WriteLine(full);
	}

	//------------------------------------------------------------------------------------------------
	protected string V(vector v)
	{
		return string.Format("%1 %2 %3", v[0].ToString(6, 3), v[1].ToString(6, 3), v[2].ToString(6, 3));
	}

	//------------------------------------------------------------------------------------------------
	protected void Collect(IEntity entity)
	{
		m_aParts.Insert(entity);
		IEntity child = entity.GetChildren();
		while (child)
		{
			Collect(child);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Straight trace; fills `hit` (position), `normal`, `collider`, `entName`. Returns false when nothing was hit.
	protected bool TraceRay(vector from, vector to, out vector hit, out vector normal, out string collider, out string entName)
	{
		TraceParam trace = new TraceParam();
		trace.Start = from;
		trace.End = to;
		trace.Flags = TraceFlags.ENTS;
		trace.IncludeArray = m_aParts;
		float f = m_World.TraceMove(trace, null);
		if (f >= 1)
			return false;

		hit = from + (to - from) * f;
		normal = trace.TraceNorm;
		collider = trace.ColliderName;
		entName = "";
		if (trace.TraceEnt)
			entName = trace.TraceEnt.ClassName();

		return true;
	}

	//------------------------------------------------------------------------------------------------
	override void Run()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
		{
			Print("GZ_CaveWireTest no WorldEditor module");
			return;
		}

		WorldEditorAPI api = worldEditor.GetApi();
		if (!api)
		{
			Print("GZ_CaveWireTest no WorldEditorAPI");
			return;
		}

		m_World = api.GetWorld();
		if (s_KeptWorld && s_KeptWorld != m_World)
			s_aKept.Clear();
		s_KeptWorld = m_World;
		m_File = FileIO.OpenFile(OUT_FILE, FileMode.WRITE);
		Line("start");
		ClearKept(api);		// a kept piece from an earlier run would overlap this one at PLACE_AT

		api.BeginEntityAction("GZ cave wire test piece");
		IEntitySource pieceSrc = api.CreateEntity(PIECE, "", 0, null, PLACE_AT, vector.Zero);
		api.EndEntityAction();
		if (!pieceSrc)
		{
			Line("FAILED to create piece " + PIECE);
			Close();
			return;
		}

		array<IEntitySource> wires = {};
		IEntity piece = api.SourceToEntity(pieceSrc);
		if (piece)
			RunWireTest(api, piece, wires);
		else
			Line("piece entity is null");

		Line("keep wires: " + m_bKeepWires);
		if (m_bKeepWires)
		{
			s_aKept.Insert(pieceSrc);
			foreach (IEntitySource w : wires)
				s_aKept.Insert(w);

			Line(string.Format("KEPT piece and %1 wires in the world at %2; press 'Delete kept test entities' when done", wires.Count(), PLACE_AT.ToString()));
			api.ClearEntitySelection();
			foreach (IEntitySource w3 : wires)
				api.AddToEntitySelection(w3);

			Line("wires are selected: press F in the viewport to fly to them");
		}
		else
		{
			// cleanup: wires first, then the piece
			foreach (IEntitySource w2 : wires)
			{
				api.BeginEntityAction("GZ cave wire test delete wire");
				api.DeleteEntity(w2);
				api.EndEntityAction();
			}

			api.BeginEntityAction("GZ cave wire test delete piece");
			api.DeleteEntity(pieceSrc);
			api.EndEntityAction();
			Line("wires and piece deleted, done");
		}

		Close();
	}

	//------------------------------------------------------------------------------------------------
	[ButtonAttribute("Delete kept test entities")]
	protected void DeleteKept()
	{
		WorldEditor worldEditor = Workbench.GetModule(WorldEditor);
		if (!worldEditor)
			return;

		WorldEditorAPI api = worldEditor.GetApi();
		if (!api)
			return;

		ClearKept(api);
	}

	//------------------------------------------------------------------------------------------------
	protected void ClearKept(WorldEditorAPI api)
	{
		BaseWorld curWorld = api.GetWorld();
		if (s_KeptWorld && curWorld && s_KeptWorld != curWorld)
		{
			s_aKept.Clear();
			s_KeptWorld = curWorld;
			return;
		}

		int n = 0;
		for (int i = s_aKept.Count() - 1; i >= 0; i--)
		{
			IEntitySource src = s_aKept[i];
			if (src)
			{
				api.BeginEntityAction("GZ cave wire test delete kept");
				api.DeleteEntity(src);
				api.EndEntityAction();
				n++;
			}
		}

		s_aKept.Clear();
		Print("GZ_CaveWireTest deleted " + n + " kept entities");
	}

	//------------------------------------------------------------------------------------------------
	protected void Close()
	{
		if (m_File)
			m_File.Close();

		m_File = null;
	}

	//------------------------------------------------------------------------------------------------
	//! Creates three wires (spans about 2, 4 and 6 m) and adds their entity sources to `wires`.
	protected void RunWireTest(WorldEditorAPI api, IEntity piece, array<IEntitySource> wires)
	{
		m_aParts.Clear();
		Collect(piece);
		int withPhysics;
		foreach (IEntity part : m_aParts)
		{
			if (part.GetPhysics())
				withPhysics++;
		}

		vector low;
		vector high;
		piece.GetWorldBounds(low, high);
		Line(string.Format("piece parts %1 withPhysics %2 | bounds min %3 max %4", m_aParts.Count(), withPhysics, V(low - PLACE_AT), V(high - PLACE_AT)));

		// Grid of columns through the bounds; the middle height of the box is air in the middle of the cave
		float midY = (low[1] + high[1]) * 0.5;
		array<vector> floors = {};
		array<vector> roofs = {};
		array<vector> roofNormals = {};
		int hits;
		int colliderReports;
		for (float x = low[0] + 2; x < high[0] - 1; x += GRID)
		{
			for (float z = low[2] + 2; z < high[2] - 1; z += GRID)
			{
				vector fHit;
				vector fN;
				string fCol;
				string fEnt;
				if (!TraceRay(Vector(x, midY, z), Vector(x, midY - REACH, z), fHit, fN, fCol, fEnt))
					continue;

				vector rHit;
				vector rN;
				string rCol;
				string rEnt;
				if (!TraceRay(fHit + Vector(0, 0.4, 0), fHit + Vector(0, REACH, 0), rHit, rN, rCol, rEnt))
					continue;

				hits++;
				float head = rHit[1] - fHit[1];
				if (colliderReports < 4)
				{
					colliderReports++;
					Line(string.Format("probe x %1 z %2 | floor y %3 n %4 collider '%5' ent %6", (x - PLACE_AT[0]).ToString(6, 2), (z - PLACE_AT[2]).ToString(6, 2), (fHit[1] - PLACE_AT[1]).ToString(6, 2), V(fN), fCol, fEnt));
						Line(string.Format("      roof y %1 n %2 collider '%3' ent %4 | headroom %5", (rHit[1] - PLACE_AT[1]).ToString(6, 2), V(rN), rCol, rEnt, head.ToString(5, 2)));
				}

				if (head >= 3 && head <= 14 && rN[1] < -0.2)
				{
					floors.Insert(fHit);
					roofs.Insert(rHit);
					roofNormals.Insert(rN);
				}
			}
		}

		Line(string.Format("probes with floor+roof %1, usable roofs (headroom 3..14 m, facing down) %2", hits, roofs.Count()));
		if (roofs.Count() < 2)
		{
			Line("RAY RESULT: not enough ceiling hits for two hooks");
			return;
		}

		int a = roofs.Count() / 2;
		array<float> spans = {2, 3, 4, 6};
		foreach (float span : spans)
		{
			int b = -1;
			float bestDelta = 1000000;
			for (int i = 0; i < roofs.Count(); i++)
			{
				if (i == a)
					continue;

				float d = vector.Distance(roofs[i], roofs[a]);
				float delta = Math.AbsFloat(d - span);
				if (delta < bestDelta)
				{
					bestDelta = delta;
					b = i;
				}
			}

			if (b < 0)
				continue;

			vector hookA = roofs[a] + roofNormals[a].Normalized() * 0.1;
			vector hookB = roofs[b] + roofNormals[b].Normalized() * 0.1;
			Line(string.Format("RAY RESULT span %1: hooks A %2 B %3 | distance %4 m | normals %5 %6", span.ToString(3, 0), V(hookA - PLACE_AT), V(hookB - PLACE_AT), vector.Distance(hookA, hookB).ToString(5, 2), V(roofNormals[a]), V(roofNormals[b])));
			IEntitySource wire = MakeWire(api, hookA, hookB);
			if (wire)
				wires.Insert(wire);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! One wire between two world points; same call sequence as SCR_PowerlineGeneratorEntity.CreatePowerLines:
	//! create without material, then in ONE edit sequence set Material, fetch the entity, convert the points to its
	//! local space, add the cable, end the sequence.
	protected IEntitySource MakeWire(WorldEditorAPI api, vector hookA, vector hookB)
	{
		api.BeginEntityAction("GZ cave wire test wire");
		IEntitySource wire = api.CreateEntity(WIRE, "", 0, null, hookA, vector.Zero);
		if (!wire)
		{
			api.EndEntityAction();
			Line("WIRE RESULT: CreateEntity returned null for " + WIRE);
			return null;
		}

		api.BeginEditSequence(wire);
		api.SetVariableValue(wire, null, "Material", WIRE_MATERIAL);
		IEntity wireEnt = api.SourceToEntity(wire);
		if (!wireEnt)
		{
			api.EndEditSequence(wire);
			api.EndEntityAction();
			Line("WIRE RESULT: SourceToEntity null after Material");
			return wire;
		}

		vector localA = wireEnt.CoordToLocal(hookA);
		vector localB = wireEnt.CoordToLocal(hookB);
		api.CreateObjectArrayVariableMember(wire, null, "Cables", "Cable", 0);
		array<ref ContainerIdPathEntry> path = { new ContainerIdPathEntry("Cables", 0) };
		api.SetVariableValue(wire, path, "StartPoint", localA.ToString(false));
		api.SetVariableValue(wire, path, "EndPoint", localB.ToString(false));
		api.EndEditSequence(wire);
		api.EndEntityAction();

		wireEnt = api.SourceToEntity(wire);
		if (!wireEnt)
		{
			Line("WIRE RESULT: entity null after EndEditSequence");
			return wire;
		}

		vector wLow;
		vector wHigh;
		wireEnt.GetWorldBounds(wLow, wHigh);
		float lowestHook = Math.Min(hookA[1], hookB[1]);
		Line(string.Format("WIRE RESULT: span %1 m, class %2, local B %3, bounds min %4 max %5, sag below lowest hook %6 m", vector.Distance(hookA, hookB).ToString(5, 2), wireEnt.ClassName(), V(localB), V(wLow - PLACE_AT), V(wHigh - PLACE_AT), (lowestHook - wLow[1]).ToString(5, 3)));
		return wire;
	}
}
#endif
