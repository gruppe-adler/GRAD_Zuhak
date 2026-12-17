#ifdef WORKBENCH
//! L in the canal tool: shapes the ground so the water has nowhere to climb, from the selected piece on, the way the
//! water runs. Only where the ground climbs: the wanted profile is the closest one that never rises (a lone bump is cut,
//! a lone dip filled, ground that already falls stays as it is). The height at the start is kept.
//!
//! The ground is moved the way roads move it: a line at the wanted heights with a road generator on it that has "adjust
//! height map" on and makes no road. Deleting such a GZ_CanalBed_ line gives the old ground back.

//! A place on the canal's middle
class GZ_CanalStation
{
	vector m_vPos;
	float m_fGround;		// terrain there before
	float m_fTarget;		// what it should be
	int m_iParent = -1;
	bool m_bReached;
	ref array<int> m_aNext = {};
}

//! Stations that get one height together
class GZ_CanalBlock
{
	float m_fValue;
	ref array<float> m_aGround = {};
	ref array<int> m_aStations = {};
	ref array<GZ_CanalBlock> m_aBelow = {};

	//------------------------------------------------------------------------------------------------
	void Median()
	{
		m_aGround.Sort();
		int count = m_aGround.Count();
		m_fValue = 0.5 * (m_aGround[(count - 1) / 2] + m_aGround[count / 2]);
	}
}

class GZ_CanalTerrain
{
	protected static const float TOLERANCE = 0.01;		// closer than this to the wanted height: leave the ground alone
	protected static const float BED = 0.6;			// half width of the canal's bed, metres
	protected static const int PRIORITY = 60;			// against roads that adjust the ground too (the village's use 0 to 100)
	static const string NAME = "GZ_CanalBed_";

	protected ref array<ref GZ_CanalStation> m_aStations = {};
	protected ref array<int> m_aRoots = {};
	protected ref array<int> m_aOrder = {};				// downstream from the start

	string m_sResult;
	ref array<vector> m_aPlanned = {};		// downstream places with the height the ground is going to (x, y, z)

	//------------------------------------------------------------------------------------------------
	//! True if the pieces should be put back on the ground (which the terrain may have been changed for). `picked` is the index of the piece to start at, `most` the most any place may be
	//! cut or filled, metres. m_sResult says what happened
	bool Run(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports, int picked, float most)
	{
		Stations(api, pieces, ports, picked);
		if (m_aOrder.Count() < 2)
			return Stop("Nothing runs on from that piece");

		Profile();

		float cut = 0;
		float fill = 0;
		int off = 0;
		foreach (int index : m_aOrder)
		{
			GZ_CanalStation station = m_aStations[index];
			float change = station.m_fTarget - station.m_fGround;
			cut = Math.Max(cut, -change);
			fill = Math.Max(fill, change);
			if (Math.AbsFloat(change) > TOLERANCE)
				off++;
		}

		Print(string.Format("GZ canal ground: %1 places downstream, %2 climb; deepest cut %3 m, highest fill %4 m", m_aOrder.Count(), off, cut, fill));
		if (off == 0)
		{
			Stop("The ground never climbs from here on: pieces put back on it");
			return true;
		}

		if (cut > most || fill > most)
			return Stop(string.Format("Nothing changed: it needs a cut of %1 m and a fill of %2 m, more than the %3 m allowed (GZ tool, Canal settings)", cut, fill, most));

		return LayBeds(api, cut, fill);
	}

	//------------------------------------------------------------------------------------------------
	protected bool Stop(string why)
	{
		m_sResult = why;
		Print("GZ canal ground: " + why);
		return false;
	}

	//------------------------------------------------------------------------------------------------
	protected int NewStation(WorldEditorAPI api, vector pos)
	{
		GZ_CanalStation station = new GZ_CanalStation();
		station.m_vPos = pos;
		station.m_fGround = api.GetTerrainSurfaceY(pos[0], pos[2]);
		station.m_fTarget = station.m_fGround;
		return m_aStations.Insert(station);
	}

	//------------------------------------------------------------------------------------------------
	protected int StationOfNode(WorldEditorAPI api, notnull map<int, int> known, int node, vector pos)
	{
		int index;
		if (known.Find(node, index))
			return index;

		index = NewStation(api, pos);
		known.Insert(node, index);
		return index;
	}

	//------------------------------------------------------------------------------------------------
	//! The water's way as a graph, and the part of it downstream of the picked piece
	protected void Stations(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports, int picked)
	{
		array<ref GZ_CanalStrip> strips = {};
		GZ_CanalWater.Strips(api, pieces, ports, strips);

		map<int, int> known = new map<int, int>();
		array<int> pickedFrom = {};
		array<int> pickedTo = {};
		foreach (GZ_CanalStrip strip : strips)
		{
			int last = strip.m_aPoints.Count() - 1;
			int first = StationOfNode(api, known, strip.m_iFrom, strip.m_aPoints[0]);
			int before = first;
			for (int p = 1; p < last; p++)
			{
				int middle = NewStation(api, strip.m_aPoints[p]);
				m_aStations[before].m_aNext.Insert(middle);
				before = middle;
			}

			int end = StationOfNode(api, known, strip.m_iTo, strip.m_aPoints[last]);
			m_aStations[before].m_aNext.Insert(end);
			if (strip.m_iPiece == picked)
			{
				pickedFrom.Insert(first);
				pickedTo.Insert(end);
			}
		}

		// where the water comes into the picked piece
		foreach (int from : pickedFrom)
		{
			if (!pickedTo.Contains(from) && !m_aRoots.Contains(from))
				m_aRoots.Insert(from);
		}

		if (m_aRoots.IsEmpty() && !pickedFrom.IsEmpty())
			m_aRoots.Insert(pickedFrom[0]);

		foreach (int root : m_aRoots)
		{
			m_aStations[root].m_bReached = true;
			m_aOrder.Insert(root);
		}

		for (int next = 0; next < m_aOrder.Count(); next++)
		{
			int here = m_aOrder[next];
			foreach (int child : m_aStations[here].m_aNext)
			{
				if (m_aStations[child].m_bReached)
					continue;

				m_aStations[child].m_bReached = true;
				m_aStations[child].m_iParent = here;
				m_aOrder.Insert(child);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The closest heights that never rise downstream (isotonic regression on the tree of stations, median per block)
	protected void Profile()
	{
		array<ref GZ_CanalBlock> blocks = {};
		blocks.Resize(m_aStations.Count());
		for (int n = m_aOrder.Count() - 1; n >= 0; n--)
		{
			int index = m_aOrder[n];
			GZ_CanalStation station = m_aStations[index];
			GZ_CanalBlock block = new GZ_CanalBlock();
			block.m_aGround.Insert(station.m_fGround);
			block.m_aStations.Insert(index);
			block.Median();
			blocks.Set(index, block);
			foreach (int child : station.m_aNext)
			{
				if (m_aStations[child].m_iParent == index)
					block.m_aBelow.Insert(blocks[child]);
			}

			// the start keeps its height
			if (station.m_iParent >= 0)
				Merge(block);
		}

		array<GZ_CanalBlock> todo = {};
		array<float> caps = {};
		foreach (int root : m_aRoots)
		{
			todo.Insert(blocks[root]);
			caps.Insert(m_aStations[root].m_fGround);
		}

		for (int t = 0; t < todo.Count(); t++)
		{
			float value = Math.Min(todo[t].m_fValue, caps[t]);
			foreach (int member : todo[t].m_aStations)
			{
				m_aStations[member].m_fTarget = value;
			}

			foreach (GZ_CanalBlock below : todo[t].m_aBelow)
			{
				todo.Insert(below);
				caps.Insert(value);
			}
		}

		// where two ways meet again, the tree saw only one of them
		bool lowered = true;
		for (int round = 0; lowered && round < m_aOrder.Count(); round++)
		{
			lowered = false;
			foreach (int up : m_aOrder)
			{
				foreach (int down : m_aStations[up].m_aNext)
				{
					if (m_aStations[down].m_fTarget <= m_aStations[up].m_fTarget + 0.0001 || m_aRoots.Contains(down))
						continue;

					m_aStations[down].m_fTarget = m_aStations[up].m_fTarget;
					lowered = true;
				}
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Takes in every block below that would be higher than this one
	protected void Merge(GZ_CanalBlock block)
	{
		while (true)
		{
			int worst = -1;
			float highest = block.m_fValue;
			for (int b = 0; b < block.m_aBelow.Count(); b++)
			{
				if (block.m_aBelow[b].m_fValue > highest)
				{
					highest = block.m_aBelow[b].m_fValue;
					worst = b;
				}
			}

			if (worst < 0)
				return;

			GZ_CanalBlock taken = block.m_aBelow[worst];
			block.m_aBelow.Remove(worst);
			foreach (float ground : taken.m_aGround)
			{
				block.m_aGround.Insert(ground);
			}

			foreach (int member : taken.m_aStations)
			{
				block.m_aStations.Insert(member);
			}

			foreach (GZ_CanalBlock under : taken.m_aBelow)
			{
				block.m_aBelow.Insert(under);
			}

			block.Median();
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Lines along the stretches that have to change, one station further on both sides so the change starts gently
	protected bool LayBeds(WorldEditorAPI api, float cut, float fill)
	{
		array<int> edgeFrom = {};
		array<int> edgeTo = {};
		foreach (int index : m_aOrder)
		{
			foreach (int next : m_aStations[index].m_aNext)
			{
				edgeFrom.Insert(index);
				edgeTo.Insert(next);
			}
		}

		array<bool> touched = {};
		touched.Resize(m_aStations.Count());
		for (int s = 0; s < m_aStations.Count(); s++)
		{
			touched[s] = false;
		}

		for (int e = 0; e < edgeFrom.Count(); e++)
		{
			if (Off(edgeFrom[e]) || Off(edgeTo[e]))
			{
				touched[edgeFrom[e]] = true;
				touched[edgeTo[e]] = true;
			}
		}

		array<bool> todo = {};
		for (int w = 0; w < edgeFrom.Count(); w++)
		{
			todo.Insert(touched[edgeFrom[w]] || touched[edgeTo[w]]);
		}

		float cell = api.GetTerrainUnitScale();
		float shoulder = Math.Max(0.1, cell * 1.2 - BED);
		float falloff = Math.Max(Math.Max(1, cell * 1.5), 2 * Math.Max(cut, fill));

		bool events = api.AreGeneratorEventsEnabled();
		if (!events)
			api.ToggleGeneratorEvents(true);

		api.BeginEntityAction("Canal: ground falls with the water");
		int beds = 0;
		int failed = 0;
		for (int pass = 0; pass < 2; pass++)
		{
			for (int first = 0; first < edgeFrom.Count(); first++)
			{
				// from the top of a stretch first
				if (!todo[first] || (pass == 0 && Fed(edgeFrom[first], edgeTo, todo)))
					continue;

				array<vector> line = {};
				Point(line, edgeFrom[first]);
				int edge = first;
				while (edge >= 0)
				{
					todo[edge] = false;
					Point(line, edgeTo[edge]);
					int reached = edgeTo[edge];
					edge = -1;
					for (int f = 0; f < edgeFrom.Count() && edge < 0; f++)
					{
						if (todo[f] && edgeFrom[f] == reached)
							edge = f;
					}
				}

				if (line.Count() < 2)
					continue;

				if (Bed(api, line, shoulder, falloff))
					beds++;
				else
					failed++;
			}
		}

		api.EndEntityAction();
		if (!events)
			api.ToggleGeneratorEvents(false);

		if (beds == 0)
			return Stop(string.Format("Could not lay the ground lines (%1 failed)", failed));

		// the engine moves the ground after this script has run, so it can't be read back here
		foreach (int station : m_aOrder)
		{
			vector place = m_aStations[station].m_vPos;
			place[1] = m_aStations[station].m_fTarget;
			m_aPlanned.Insert(place);
		}

		m_sResult = string.Format("Ground shaped: %1 line(s), cut up to %2 m, filled up to %3 m. Delete the GZ_CanalBed_ lines to undo", beds, cut, fill);
		Print(string.Format("GZ canal ground: grid %1 m, shoulder %2 m, falloff %3 m. %4", cell, shoulder, falloff, m_sResult));
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected bool Off(int station)
	{
		return Math.AbsFloat(m_aStations[station].m_fTarget - m_aStations[station].m_fGround) > TOLERANCE;
	}

	//------------------------------------------------------------------------------------------------
	//! Does an edge still to be laid run into this station?
	protected bool Fed(int station, notnull array<int> edgeTo, notnull array<bool> todo)
	{
		for (int e = 0; e < edgeTo.Count(); e++)
		{
			if (todo[e] && edgeTo[e] == station)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Adds the station to the line at its wanted height; places all but on top of each other once
	protected void Point(notnull array<vector> line, int station)
	{
		vector pos = m_aStations[station].m_vPos;
		pos[1] = m_aStations[station].m_fTarget;
		if (line.IsEmpty() || vector.DistanceXZ(line[line.Count() - 1], pos) > 0.15)
			line.Insert(pos);
	}

	//------------------------------------------------------------------------------------------------
	//! A polyline with a road generator that only adjusts the height map. The editor logs once that such a generator wants
	//! a spline for its road; there is no road here
	protected bool Bed(WorldEditorAPI api, notnull array<vector> line, float shoulder, float falloff)
	{
		vector origin = line[0];
		string name = string.Format("%1%2_%3", NAME, System.GetTickCount(), Math.RandomInt(0, 1000000));
		int layer = api.GetCurrentEntityLayerId();
		IEntitySource shape = api.CreateEntity("PolylineShapeEntity", name, layer, null, origin, vector.Zero);
		if (!shape)
			return false;

		foreach (int i, vector point : line)
		{
			api.CreateObjectArrayVariableMember(shape, null, "Points", "ShapePoint", i);
			if (i == 0)
				continue;

			vector local = point - origin;
			api.SetVariableValue(shape, { new ContainerIdPathEntry("Points", i) }, "Position", string.Format("%1 %2 %3", local[0], local[1], local[2]));
		}

		IEntitySource generator = api.CreateEntity("RoadGeneratorEntity", string.Empty, layer, shape, vector.Zero, vector.Zero);
		if (!generator)
		{
			api.DeleteEntity(shape);
			return false;
		}

		float width = 2 * BED;
		api.SetVariableValue(generator, null, "GenerateRoad", "0");
		api.SetVariableValue(generator, null, "RoadClearance", "0");
		api.SetVariableValue(generator, null, "RoadWidth", width.ToString());
		api.SetVariableValue(generator, null, "FalloffStartWidth", shoulder.ToString());
		api.SetVariableValue(generator, null, "RoadFalloffWidth", falloff.ToString());
		api.SetVariableValue(generator, null, "AdjustHeightMapPriority", PRIORITY.ToString());
		// last: this is what moves the ground
		return api.SetVariableValue(generator, null, "AdjustHeightMap", "1");
	}
}
#endif
