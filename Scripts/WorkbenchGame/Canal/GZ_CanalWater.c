#ifdef WORKBENCH
//! The canal's water: river entities laid along the pieces. River materials don't draw on a model, so the water that
//! flows can't be part of the pieces. One polyline with a river per stretch of canal, named NAME..., rebuilt whenever
//! the canal tool changes a piece of it.

//! One piece's centre line from one node to another, the way the water runs
class GZ_CanalStrip
{
	int m_iFrom;
	int m_iTo;
	int m_iWidth;
	bool m_bSelected;
	bool m_bUsed;
	ref array<vector> m_aPoints = {};	// world
}

class GZ_CanalWater
{
	protected static const float LEVEL = 0.055;		// water above the piece's pivot, as canal_build.py's WATER_Z
	protected static const float JOIN = 0.25;		// ends this close are one node
	protected static const float NEAR = 0.2;		// a river with a point this close to a stretch belongs to it

	protected ref array<vector> m_aNodes = {};
	protected ref map<int, ref array<int>> m_mCells = new map<int, ref array<int>>();
	protected ref array<ref GZ_CanalStrip> m_aStrips = {};

	//------------------------------------------------------------------------------------------------
	//! Lays the water again for every stretch that passes one of `at` (or for every canal). `water` holds the canal
	//! rivers' polylines in the world and is kept up to date. Returns how many rivers were laid
	static int Sync(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports, notnull array<IEntitySource> water, notnull array<vector> at, bool everything)
	{
		GZ_CanalWater canal = new GZ_CanalWater();
		canal.Gather(api, pieces, ports);
		canal.Select(at, everything);
		canal.Remove(api, water, at, everything);
		return canal.Lay(api, water);
	}

	//------------------------------------------------------------------------------------------------
	protected int CellKey(int x, int z)
	{
		return (x * 73856093) ^ (z * 19349663);
	}

	//------------------------------------------------------------------------------------------------
	//! The node at a place where pieces join, made if there is none
	protected int NodeAt(vector pos)
	{
		int x = Math.Floor(pos[0]);
		int z = Math.Floor(pos[2]);
		array<int> cell;
		for (int dx = -1; dx <= 1; dx++)
		{
			for (int dz = -1; dz <= 1; dz++)
			{
				if (!m_mCells.Find(CellKey(x + dx, z + dz), cell))
					continue;

				foreach (int n : cell)
				{
					if (vector.Distance(m_aNodes[n], pos) < JOIN)
						return n;
				}
			}
		}

		int made = m_aNodes.Insert(pos);
		if (!m_mCells.Find(CellKey(x, z), cell))
		{
			cell = new array<int>();
			m_mCells.Insert(CellKey(x, z), cell);
		}

		cell.Insert(made);
		return made;
	}

	//------------------------------------------------------------------------------------------------
	//! A node inside a piece, that nothing else joins
	protected int OwnNode(vector pos)
	{
		return m_aNodes.Insert(pos);
	}

	//------------------------------------------------------------------------------------------------
	protected vector World(vector mat[4], vector local)
	{
		return mat[3] + mat[0] * local[0] + mat[1] * local[1] + mat[2] * local[2];
	}

	//------------------------------------------------------------------------------------------------
	//! A strip between two nodes; `bend` is a point of the piece half way, if the way there is no straight line
	protected void Add(int from, int to, int width, vector lift, bool curved = false, vector bend = vector.Zero)
	{
		GZ_CanalStrip strip = new GZ_CanalStrip();
		strip.m_iFrom = from;
		strip.m_iTo = to;
		strip.m_iWidth = width;
		strip.m_aPoints.Insert(m_aNodes[from] + lift);
		if (curved)
			strip.m_aPoints.Insert(bend);

		strip.m_aPoints.Insert(m_aNodes[to] + lift);
		m_aStrips.Insert(strip);
	}

	//------------------------------------------------------------------------------------------------
	protected void Gather(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports)
	{
		array<ref array<int>> ends = {};	// per piece: the node at each port
		foreach (GZ_CanalPiece some : pieces)
		{
			array<int> none = new array<int>();
			none.Resize(3);
			none.Set(0, -1);
			none.Set(1, -1);
			none.Set(2, -1);
			ends.Insert(none);
		}

		foreach (GZ_CanalPort port : ports)
		{
			ends[port.m_iWorld].Set(port.m_iPort, NodeAt(port.m_vPos));
		}

		foreach (int w, GZ_CanalPiece piece : pieces)
		{
			IEntity entity = api.SourceToEntity(piece.m_Src);
			if (!entity || ends[w][0] < 0)
				continue;

			vector mat[4];
			entity.GetWorldTransform(mat);
			vector lift = mat[1] * LEVEL;
			// how far a closed head reaches into its piece (canal_build.py: half the cross section's width)
			float head = 0.46 + 0.05 * piece.m_iWidth;
			int kind = piece.m_iKind;
			if (kind == GZ_CanalKit.START)
			{
				// from the pipe's mouth to the piece's one end
				int mouth = OwnNode(World(mat, Vector(0, 0, head - 0.03)));
				Add(mouth, ends[w][0], piece.m_iWidth, lift);
			}
			else if (kind == GZ_CanalKit.END)
			{
				int wall = OwnNode(World(mat, Vector(0, 0, 1.25 - head)));
				Add(ends[w][0], wall, piece.m_iWidth, lift);
			}
			else if (kind == GZ_CanalKit.TEE)
			{
				int middle = OwnNode(World(mat, "0 0 1"));
				Add(ends[w][0], middle, piece.m_iWidth, lift);
				Add(middle, ends[w][1], piece.m_iWidth, lift);
				Add(middle, ends[w][2], piece.m_iWidth, lift);
			}
			else
			{
				float turn = GZ_CanalKit.TurnOf(kind);
				vector half = GZ_CanalPath.Chord(turn * 0.5) * 0.5;
				Add(ends[w][0], ends[w][1], piece.m_iWidth, lift, turn != 0, World(mat, half) + lift);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsNear(vector pos, notnull array<vector> at)
	{
		foreach (vector other : at)
		{
			if (vector.DistanceSqXZ(pos, other) < NEAR * NEAR)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! The stretches to lay: all joined to a node near one of `at`
	protected void Select(notnull array<vector> at, bool everything)
	{
		array<bool> taken = {};
		foreach (vector node : m_aNodes)
		{
			taken.Insert(everything || IsNear(node, at));
		}

		bool grew = true;
		while (grew)
		{
			grew = false;
			foreach (GZ_CanalStrip strip : m_aStrips)
			{
				if (strip.m_bSelected || (!taken[strip.m_iFrom] && !taken[strip.m_iTo]))
					continue;

				strip.m_bSelected = true;
				taken[strip.m_iFrom] = true;
				taken[strip.m_iTo] = true;
				grew = true;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Takes out the rivers that lay along the stretches to be laid again, or where pieces were
	protected void Remove(WorldEditorAPI api, notnull array<IEntitySource> water, notnull array<vector> at, bool everything)
	{
		array<vector> here = {};
		here.Copy(at);
		foreach (GZ_CanalStrip strip : m_aStrips)
		{
			if (!strip.m_bSelected)
				continue;

			here.Insert(m_aNodes[strip.m_iFrom]);
			here.Insert(m_aNodes[strip.m_iTo]);
		}

		for (int i = water.Count() - 1; i >= 0; i--)
		{
			IEntitySource shape = water[i];
			IEntity entity = api.SourceToEntity(shape);
			BaseContainerList points = shape.GetObjectArray("Points");
			if (!entity || !points)
				continue;

			bool ours = everything;
			vector origin = entity.GetOrigin();
			for (int p = 0; p < points.Count() && !ours; p++)
			{
				vector position;
				points.Get(p).Get("Position", position);
				ours = IsNear(origin + position, here);
			}

			if (!ours)
				continue;

			// the river before its line
			for (int c = shape.GetNumChildren() - 1; c >= 0; c--)
			{
				api.DeleteEntity(shape.GetChild(c).ToEntitySource());
			}

			api.DeleteEntity(shape);
			water.Remove(i);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Is there a strip still to be laid that runs into this node?
	protected bool Fed(int node, int width)
	{
		foreach (GZ_CanalStrip strip : m_aStrips)
		{
			if (strip.m_bSelected && !strip.m_bUsed && strip.m_iTo == node && strip.m_iWidth == width)
				return true;
		}

		return false;
	}

	//------------------------------------------------------------------------------------------------
	//! Chains the strips into lines, from the upstream ends first, straight on through a junction
	protected int Lay(WorldEditorAPI api, notnull array<IEntitySource> water)
	{
		int laid = 0;
		for (int pass = 0; pass < 2; pass++)
		{
			foreach (GZ_CanalStrip first : m_aStrips)
			{
				if (!first.m_bSelected || first.m_bUsed || (pass == 0 && Fed(first.m_iFrom, first.m_iWidth)))
					continue;

				array<vector> line = {};
				GZ_CanalStrip strip = first;
				while (strip)
				{
					strip.m_bUsed = true;
					foreach (vector point : strip.m_aPoints)
					{
						if (line.IsEmpty() || vector.Distance(line[line.Count() - 1], point) > 0.15)
							line.Insert(point);
					}

					int count = line.Count();
					vector ahead = vector.Zero;
					if (count > 1)
						ahead = (line[count - 1] - line[count - 2]).Normalized();

					int node = strip.m_iTo;
					strip = null;
					float best = -2;
					foreach (GZ_CanalStrip next : m_aStrips)
					{
						if (!next.m_bSelected || next.m_bUsed || next.m_iFrom != node || next.m_iWidth != first.m_iWidth)
							continue;

						float straight = vector.Dot((next.m_aPoints[1] - next.m_aPoints[0]).Normalized(), ahead);
						if (straight > best)
						{
							best = straight;
							strip = next;
						}
					}
				}

				if (line.Count() > 1 && Create(api, line, first.m_iWidth, water))
					laid++;
			}
		}

		return laid;
	}

	//------------------------------------------------------------------------------------------------
	//! A river along the line, in the channel's width of water, widened so it reaches under the banks where they wander out
	protected bool Create(WorldEditorAPI api, notnull array<vector> line, int width, notnull array<IEntitySource> water)
	{
		array<float> widths = {0.21, 0.32, 0.42};
		IEntitySource shape = GZ_CanalRiver.Lay(api, line, widths[width], GZ_CanalRiver.MATERIAL, false, api.GetCurrentEntityLayerId());
		if (!shape)
			return false;

		water.Insert(shape);
		return true;
	}
}
#endif
