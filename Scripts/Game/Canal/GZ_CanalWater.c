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
	int m_iPiece;		// index in the tool's piece list
	int m_iArm;			// which of the piece's arms (T junction: 0 to 2), else 0
	bool m_bTurned;		// runs against the way the piece was built
	ref array<vector> m_aPoints = {};	// world
}

class GZ_CanalWater
{
	protected static const float LEVEL = 0.055;		// water above the piece's pivot, as canal_build.py's WATER_Z
	protected static const float JOIN = 0.25;		// ends this close are one node
	protected static const float NEAR = 0.2;		// a river with a point this close to a stretch belongs to it
	protected static const float PIPE_WATER = 0.43;	// where the river starts in a start piece: inside the pipe's mouth
	protected static const float POINT_WITHIN = 0.8;	// how close to a canal's middle the cursor has to be to turn it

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
	protected GZ_CanalStrip Add(int from, int to, int width, vector lift, bool curved = false, vector bend = vector.Zero)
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
		return strip;
	}

	//------------------------------------------------------------------------------------------------
	//! The other way round
	protected void Reverse(GZ_CanalStrip strip)
	{
		int from = strip.m_iFrom;
		strip.m_iFrom = strip.m_iTo;
		strip.m_iTo = from;
		array<vector> points = {};
		for (int i = strip.m_aPoints.Count() - 1; i >= 0; i--)
		{
			points.Insert(strip.m_aPoints[i]);
		}

		strip.m_aPoints = points;
		strip.m_bTurned = !strip.m_bTurned;
	}

	//------------------------------------------------------------------------------------------------
	//! Which component of a placed piece is the canal's, -1 if it has none
	protected static int ComponentOf(IEntitySource src)
	{
		for (int i = src.GetComponentCount() - 1; i >= 0; i--)
		{
			if (src.GetComponent(i).GetClassName() == "GZ_CanalPieceComponent")
				return i;
		}

		return -1;
	}

	//------------------------------------------------------------------------------------------------
	//! A bit per arm of the piece whose water is turned round
	static int TurnedArms(IEntitySource src)
	{
		int at = ComponentOf(src);
		int arms = 0;
		if (at >= 0)
			src.GetComponent(at).Get("m_iTurned", arms);

		return arms;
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
			int first = m_aStrips.Count();
			if (kind == GZ_CanalKit.START)
			{
				// from inside the pipe to the piece's one end
				int mouth = OwnNode(World(mat, Vector(0, 0, PIPE_WATER)));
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
				GZ_CanalStrip arm1 = Add(middle, ends[w][1], piece.m_iWidth, lift);
				arm1.m_iArm = 1;
				GZ_CanalStrip arm2 = Add(middle, ends[w][2], piece.m_iWidth, lift);
				arm2.m_iArm = 2;
			}
			else if (kind == GZ_CanalKit.WIDEN || kind == GZ_CanalKit.NARROW)
			{
				// a river has one width: the step is taken half way along the adapter
				int half = OwnNode(World(mat, "0 0 0.5"));
				Add(ends[w][0], half, piece.m_iWidth, lift);
				Add(half, ends[w][1], piece.m_iWidth + GZ_CanalKit.WidthStep(kind, 1), lift);
			}
			else
			{
				float turn = GZ_CanalKit.TurnOf(kind);
				vector bend = GZ_CanalKit.Chord(turn * 0.5) * 0.5;
				Add(ends[w][0], ends[w][1], piece.m_iWidth, lift, turn != 0, World(mat, bend) + lift);
			}

			int turned = TurnedArms(piece.m_Src);
			for (int s = first; s < m_aStrips.Count(); s++)
			{
				GZ_CanalStrip strip = m_aStrips[s];
				strip.m_iPiece = w;
				if (turned & (1 << strip.m_iArm))
					Reverse(strip);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Every piece's centre lines, each from where its water comes to where it goes
	static void Strips(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports, notnull array<ref GZ_CanalStrip> strips)
	{
		GZ_CanalWater canal = new GZ_CanalWater();
		canal.Gather(api, pieces, ports);
		foreach (GZ_CanalStrip strip : canal.m_aStrips)
		{
			strips.Insert(strip);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Every stretch of water within `reach` of a place, as arrows the way it runs
	static void Flow(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports, vector near, float reach, notnull array<vector> from, notnull array<vector> to)
	{
		GZ_CanalWater canal = new GZ_CanalWater();
		canal.Gather(api, pieces, ports);
		foreach (GZ_CanalStrip strip : canal.m_aStrips)
		{
			int last = strip.m_aPoints.Count() - 1;
			vector start = strip.m_aPoints[0];
			vector along = strip.m_aPoints[last] - start;
			if (along.Length() < 0.3 || vector.Distance(start, near) > reach)
				continue;

			from.Insert(start + along * 0.3);
			to.Insert(start + along * 0.7);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Turns round the water of the stretch that passes `at`: from there both ways until a junction or an end. All of it
	//! ends up running against the way the strip at `at` ran. Written to the pieces; `nodes`: where the stretch goes
	static bool Turn(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, notnull array<ref GZ_CanalPort> ports, vector at, notnull array<vector> nodes)
	{
		GZ_CanalWater canal = new GZ_CanalWater();
		canal.Gather(api, pieces, ports);
		return canal.TurnStretch(api, pieces, at, nodes);
	}

	//------------------------------------------------------------------------------------------------
	protected bool TurnStretch(WorldEditorAPI api, notnull array<ref GZ_CanalPiece> pieces, vector at, notnull array<vector> nodes)
	{
		GZ_CanalStrip pointed;
		float best = POINT_WITHIN;
		foreach (GZ_CanalStrip strip : m_aStrips)
		{
			for (int p = 0; p < strip.m_aPoints.Count() - 1; p++)
			{
				vector from = strip.m_aPoints[p];
				vector along = strip.m_aPoints[p + 1] - from;
				float length = along[0] * along[0] + along[2] * along[2];
				float share = 0;
				if (length > 0)
					share = Math.Clamp(((at[0] - from[0]) * along[0] + (at[2] - from[2]) * along[2]) / length, 0, 1);

				float off = vector.DistanceXZ(at, from + along * share);
				if (off < best)
				{
					best = off;
					pointed = strip;
				}
			}
		}

		if (!pointed)
		{
			Print(string.Format("GZ canal: no canal within %1 m of the cursor (%2 pieces, %3 stretches of water)", POINT_WITHIN, pieces.Count(), m_aStrips.Count()));
			return false;
		}

		// which strips meet where
		map<int, ref array<GZ_CanalStrip>> meet = new map<int, ref array<GZ_CanalStrip>>();
		foreach (GZ_CanalStrip some : m_aStrips)
		{
			array<int> both = {some.m_iFrom, some.m_iTo};
			foreach (int node : both)
			{
				array<GZ_CanalStrip> here;
				if (!meet.Find(node, here))
				{
					here = new array<GZ_CanalStrip>();
					meet.Insert(node, here);
				}

				here.Insert(some);
			}
		}

		// turn the one pointed at, then carry that direction along the stretch both ways
		Reverse(pointed);
		pointed.m_bUsed = true;
		array<GZ_CanalStrip> stretch = {pointed};
		for (int next = 0; next < stretch.Count(); next++)
		{
			GZ_CanalStrip done = stretch[next];
			array<int> ends = {done.m_iFrom, done.m_iTo};
			foreach (int side, int joint : ends)
			{
				array<GZ_CanalStrip> there = meet.Get(joint);
				if (there.Count() != 2)
					continue;

				GZ_CanalStrip other = there[0];
				if (other == done)
					other = there[1];

				if (other.m_bUsed)
					continue;

				// after `done` (side 1) it starts here, before it (side 0) it ends here
				if ((side == 1 && other.m_iFrom != joint) || (side == 0 && other.m_iTo != joint))
					Reverse(other);

				other.m_bUsed = true;
				stretch.Insert(other);
			}
		}

		// per piece: set or clear the bit of each arm in the stretch
		map<int, int> arms = new map<int, int>();
		foreach (GZ_CanalStrip changed : stretch)
		{
			int bits;
			if (!arms.Find(changed.m_iPiece, bits))
				bits = TurnedArms(pieces[changed.m_iPiece].m_Src);

			int bit = 1 << changed.m_iArm;
			if (changed.m_bTurned)
				bits = bits | bit;
			else if (bits & bit)
				bits = bits - bit;

			arms.Set(changed.m_iPiece, bits);
			nodes.Insert(m_aNodes[changed.m_iFrom]);
			nodes.Insert(m_aNodes[changed.m_iTo]);
		}

		api.BeginEntityAction("Canal: turn the water");
		foreach (int piece, int value : arms)
		{
			IEntitySource src = pieces[piece].m_Src;
			int component = ComponentOf(src);
			if (component < 0)
			{
				Print(string.Format("GZ canal: piece %1 has no GZ_CanalPieceComponent (%2 components), can't turn it", piece, src.GetComponentCount()), LogLevel.WARNING);
				continue;
			}

			bool written = api.SetVariableValue(src, { new ContainerIdPathEntry("components", component) }, "m_iTurned", value.ToString());
			Print(string.Format("GZ canal: piece %1 turned = %2 (written: %3, reads back %4)", piece, value, written, TurnedArms(src)));
		}

		api.EndEntityAction();
		Print(string.Format("GZ canal: %1 stretch(es) turned on %2 piece(s)", stretch.Count(), arms.Count()));
		return true;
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
		// the line runs the way the water should. The engine moves it the other way unless ReverseFlow is on
		IEntitySource shape = GZ_CanalRiver.Lay(api, line, widths[width], GZ_CanalRiver.MATERIAL, true, api.GetCurrentEntityLayerId());
		if (!shape)
			return false;

		water.Insert(shape);
		return true;
	}
}
#endif
