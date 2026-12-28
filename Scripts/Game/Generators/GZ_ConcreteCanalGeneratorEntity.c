[EntityEditorProps(category: "GameScripted/Generators", description: "Concrete canal generator: a cast concrete channel along the line of a small canal, closed in every corner", dynamicBox: true, visible: false)]
class GZ_ConcreteCanalGeneratorEntityClass : GZ_StreamGeneratorBaseEntityClass
{
}

//! One model of the canal, placed
class GZ_ConcreteCanalPiece
{
	string m_sPrefab;
	vector m_vPosition;
	float m_fYaw;			// clockwise from above
	float m_fRise;			// how far it climbs towards its own front [deg]
	float m_fLength;		// of a straight piece, 0 for the others
}

//! A stretch of the line without the usual pieces, with a piece made for that place or with nothing (a pipe, a bridge)
[BaseContainerProps()]
class GZ_ConcreteCanalOwnStretch
{
	[Attribute(defvalue: "0", desc: "Where it starts: metres along the line, negative = counted back from the end of the line")]
	float m_fFrom;

	[Attribute(defvalue: "0", desc: "Where it ends: metres along the line, 0 or negative = counted back from the end of the line")]
	float m_fTo;

	[Attribute(defvalue: "", uiwidget: UIWidgets.ResourceNamePicker, desc: "Placed at the start of the stretch, looking along the line, origin at the height of the water. Empty = nothing", params: "et")]
	ResourceName m_sPrefab;

	[Attribute(defvalue: "0", desc: "The piece reaches over the end of the canal before it")]
	bool m_bCoversStart;

	[Attribute(defvalue: "0", desc: "The piece reaches over the start of the canal after it")]
	bool m_bCoversEnd;
}

//! Place this entity as a child of the line the canal's water runs on. That one line is all it needs. Changes no ground.
//! Straight pieces of 4, 2, 1 and 0.5 m fill the runs, a corner piece sits on every bend and reaches over the ends of the runs beside it, so the points may stand at any distance.
//! Foundation blocks go below where the ground drops away. Own Stretches keep places free for a pipe or put a special piece there (weir adapter, chute).
//! With Preview Only ticked it only draws: white = kerbs, yellow = corner pieces, blue = own pieces, brown = foundation blocks.
//! The models, their measures and a Python copy of this layout: Docs/blender/concrete_canal
class GZ_ConcreteCanalGeneratorEntity : GZ_StreamGeneratorBaseEntity
{
	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Moves the canal up or down against the water. At 0 the kerb stands 16 cm above the water [m]", params: "-0.5 0.5 0.01", category: "Canal")]
	protected float m_fHeight;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Leave this much of the line free at its start [m]", params: "0 100 0.1", category: "Canal")]
	protected float m_fStartGap;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "Leave this much of the line free at its end [m]", params: "0 100 0.1", category: "Canal")]
	protected float m_fEndGap;

	[Attribute(defvalue: "0", uiwidget: UIWidgets.Slider, desc: "If another canal goes on at the end of this line: its turn there, to the right positive. Closes the joint with a corner piece. 0 = the canal ends here [deg]", params: "-90 90 0.5", category: "Canal")]
	protected float m_fTurnAfterEnd;

	[Attribute(defvalue: "1", desc: "Leave out pieces that would be completely under the ground", category: "Canal")]
	protected bool m_bSkipBuried;

	[Attribute(desc: "Places without the usual pieces: pipes, bridges, weir adapter, chute", category: "Canal")]
	protected ref array<ref GZ_ConcreteCanalOwnStretch> m_aOwnStretches;

	[Attribute(defvalue: "0.025", uiwidget: UIWidgets.Slider, desc: "Points closer than this to a straight run make no corner. Higher values give fewer corners, but the water comes closer to the wall [m]", params: "0.005 0.15 0.005", category: "Canal")]
	protected float m_fTolerance;

	[Attribute(defvalue: "3", uiwidget: UIWidgets.Slider, desc: "Foundation blocks reach down to the ground, but not further than this below the canal. 0 = no blocks [m]", params: "0 8 0.5", category: "Foundation")]
	protected float m_fFoundation;

#ifdef WORKBENCH

	// measures of the models, see cc_profile.py
	protected static const float HALF_WIDTH = 0.40;			//!< [m] outer
	protected static const float WATER_WIDTH = 0.52;		//!< [m] wider water comes out of the walls
	protected static const float KERB = 0.16;				//!< [m] over the water
	protected static const float FOOT = 0.72;				//!< [m] underside below the water
	protected static const float CORNER_REACH = 0.33;		//!< [m] arm of a corner piece past the turn of its walls
	protected static const float LAP = 0.04;				//!< [m] least cover of a corner piece over a straight one
	protected static const float SHORTEST = 0.5;			//!< [m]
	protected static const float BLOCK_LENGTH = 2;
	protected static const float BLOCK_HEIGHT = 1;

	protected static const ref array<string> FOUR = {
		"{59FA9E786DDE06FE}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_4m_A.et",
		"{4EE3AF6CB428E7D2}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_4m_B.et",
		"{72A75F706EE996C2}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_4m_C.et"
	};

	protected static const ref array<string> TWO = {
		"{23854CCE63066965}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_2m_A.et",
		"{374914BCCA05570C}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_2m_B.et"
	};

	protected static const string ONE = "{729E21CD714A6339}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_1m.et";
	protected static const string HALF = "{4E74B59F50ABCC3E}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_05m.et";
	protected static const string BLOCK = "{4F7703FE6B7E841C}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Foot.et";

	protected static const ref array<int> CORNER_ANGLES = { 0, 5, 10, 15, 20, 25, 30, 35, 40, 45, 50, 55, 60, 70, 80, 90 };
	protected static const ref array<string> CORNERS = {
		"{8A41B604A4E8BB57}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_00.et",
		"{FDC969155B5FC9FA}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_05.et",
		"{2CA653CFF1B9C945}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_10.et",
		"{C95574B261689E1F}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_15.et",
		"{5D538DCE07ABD330}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_20.et",
		"{5C5B098A83B89EF7}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_25.et",
		"{1878B60757A25DAD}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_30.et",
		"{DB76ECAB8B4BA358}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_35.et",
		"{FA40DF23E8A45152}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_40.et",
		"{F5593DC3FAF9A3A8}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_45.et",
		"{504228BD8478EB68}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_50.et",
		"{FBC4953EF30423A9}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_55.et",
		"{EA3C1E449F64D922}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_60.et",
		"{394BC33F21B49474}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_70.et",
		"{432E5EDDE2D49725}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_80.et",
		"{8624F18D1FC4AB5D}Prefabs/Structures/Irrigation/ConcreteCanal/GZ_ConcreteCanal_Corner_90.et"
	};

	protected ref array<ref array<vector>> m_aParts;	//!< stretches of canal, each with its ends and bends at the height of the water (world)
	protected ref array<ref GZ_ConcreteCanalPiece> m_aOwnPieces;
	protected ref array<ref GZ_ConcreteCanalPiece> m_aCornerPieces;
	protected ref array<ref GZ_ConcreteCanalPiece> m_aStraight;
	protected ref array<ref GZ_ConcreteCanalPiece> m_aBlocks;
	protected float m_fLength;
	protected int m_iBuried;
	protected float m_fBuried;							//!< [m] of the canal with the ground over its kerb
	protected float m_fHanging;							//!< [m] where the blocks do not reach the ground

	//------------------------------------------------------------------------------------------------
	protected override string Label()
	{
		return "GZ concrete canal";
	}

	//------------------------------------------------------------------------------------------------
	protected override bool Measure(WorldEditorAPI api)
	{
		m_aParts = {};
		m_aOwnPieces = {};
		m_aCornerPieces = {};
		m_aStraight = {};
		m_aBlocks = {};
		m_fLength = 0;
		m_iBuried = 0;
		m_fBuried = 0;
		m_fHanging = 0;

		ShapeEntity shape = ShapeEntity.Cast(api.SourceToEntity(m_ParentShapeSource));
		if (!shape)
			return false;

		array<vector> curve = WorldCurve(shape);
		if (curve.Count() < 2)
		{
			curve = {};
			shape.GetPointsPositions(curve);
			foreach (int c, vector local : curve)
			{
				curve[c] = shape.CoordToParent(local);
			}
		}

		float offset = m_fHeight + WaterOffset();
		array<vector> path = {};
		float ground;
		foreach (vector point : curve)
		{
			// a click beside the ground can put a point kilometres away
			if (!api.TryGetTerrainSurfaceY(point[0], point[2], ground))
			{
				PrintFormat("%1: the line leaves the terrain at %2, nothing was placed. Move or delete that point", Label(), point, level: LogLevel.WARNING);
				return false;
			}

			point[1] = point[1] + offset;
			if (path.IsEmpty() || vector.Distance(path[path.Count() - 1], point) > 0.01)
				path.Insert(point);
		}

		if (!Trim(path, m_fStartGap) || !TrimEnd(path, m_fEndGap))
		{
			PrintFormat("%1: nothing is left of the line between the free start and end", Label(), level: LogLevel.WARNING);
			return false;
		}

		if (!Divide(path))
			return false;

		if (!MeasureGround(api))
			return false;

		if (m_bSkipBuried)
		{
			SkipBuried(api, m_aStraight);
			SkipBuried(api, m_aCornerPieces);
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Splits the line at the own stretches and lays out what is left
	protected bool Divide(notnull array<vector> path)
	{
		float total;
		for (int i = 1, count = path.Count(); i < count; i++)
		{
			total += vector.Distance(path[i - 1], path[i]);
		}

		// in the order they come along the line
		array<ref GZ_ConcreteCanalOwnStretch> own = {};
		array<float> starts = {};
		array<float> ends = {};
		if (m_aOwnStretches)
		{
			foreach (GZ_ConcreteCanalOwnStretch stretch : m_aOwnStretches)
			{
				if (!stretch)
					continue;

				float start = stretch.m_fFrom;
				if (start < 0)
					start += total;

				float end = stretch.m_fTo;
				if (end <= 0)
					end += total;

				if (start < -0.01 || end > total + 0.01 || end <= start)
				{
					PrintFormat("%1: an own stretch runs from %2 to %3 m, but the canal has %4 m", Label(), start, end, total, level: LogLevel.WARNING);
					return false;
				}

				int slot = starts.Count();
				while (slot > 0 && starts[slot - 1] > start)
				{
					slot--;
				}

				own.InsertAt(stretch, slot);
				starts.InsertAt(start, slot);
				ends.InsertAt(end, slot);
			}
		}

		RandomGenerator random = new RandomGenerator();
		random.SetSeed(m_iSeed);
		float at;
		bool covered;
		foreach (int n, GZ_ConcreteCanalOwnStretch gap : own)
		{
			if (starts[n] - at > 0.05)
				AddPart(random, path, at, starts[n], covered, gap.m_bCoversStart, 0);

			if (!gap.m_sPrefab.IsEmpty())
			{
				array<vector> stretchPath = {};
				Cut(path, starts[n], ends[n], stretchPath);
				vector way = stretchPath[1] - stretchPath[0];
				Add(m_aOwnPieces, gap.m_sPrefab, stretchPath[0], Math.Atan2(way[0], way[2]) * Math.RAD2DEG, 0);
			}

			at = ends[n];
			covered = gap.m_bCoversEnd;
		}

		if (total - at > 0.05)
			AddPart(random, path, at, total, covered, false, m_fTurnAfterEnd);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! The part of the line between two places [m]
	protected void Cut(notnull array<vector> path, float from, float to, notnull array<vector> result)
	{
		float along;
		for (int i = 1, count = path.Count(); i < count; i++)
		{
			vector way = path[i] - path[i - 1];
			float length = way.Length();
			if (length < 0.0001)
				continue;

			float next = along + length;
			if (result.IsEmpty() && next > from)
				result.Insert(path[i - 1] + way * ((from - along) / length));

			if (!result.IsEmpty())
			{
				if (next >= to - 0.01 || i == count - 1)
				{
					result.Insert(path[i - 1] + way * (Math.Min(to - along, length) / length));
					return;
				}

				if (next > from + 0.01)
					result.Insert(path[i]);
			}

			along = next;
		}
	}

	//------------------------------------------------------------------------------------------------
	protected void AddPart(notnull RandomGenerator random, notnull array<vector> path, float from, float to, bool coveredStart, bool coveredEnd, float turnAfter)
	{
		array<vector> piece = {};
		Cut(path, from, to, piece);
		array<vector> corners = {};
		Simplify(piece, corners);
		if (corners.Count() < 2)
			return;

		m_aParts.Insert(corners);
		LayOut(random, corners, coveredStart, coveredEnd, turnAfter);
	}

	//------------------------------------------------------------------------------------------------
	//! Takes out what is under the ground over its whole length and width
	protected void SkipBuried(WorldEditorAPI api, notnull array<ref GZ_ConcreteCanalPiece> pieces)
	{
		for (int i = pieces.Count() - 1; i >= 0; i--)
		{
			GZ_ConcreteCanalPiece piece = pieces[i];
			vector front = Vector(Math.Sin(piece.m_fYaw * Math.DEG2RAD), Math.Tan(piece.m_fRise * Math.DEG2RAD), Math.Cos(piece.m_fYaw * Math.DEG2RAD));
			vector right = Vector(front[2], 0, -front[0]);
			bool buried = true;
			for (int step = 0; step <= 2; step++)
			{
				float along = (step - 1) * CORNER_REACH;
				if (piece.m_fLength > 0)
					along = step * 0.5 * piece.m_fLength;

				for (int side = -1; side <= 1; side++)
				{
					vector place = piece.m_vPosition + front * along + right * (side * HALF_WIDTH);
					float ground;
					if (!api.TryGetTerrainSurfaceY(place[0], place[2], ground) || ground < place[1] + KERB + 0.05)
						buried = false;
				}
			}

			if (!buried)
				continue;

			pieces.RemoveOrdered(i);
			m_iBuried++;
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \return height of the river's surface over its line, 0 if there is no river yet
	protected float WaterOffset()
	{
		for (int i = 0, count = m_ParentShapeSource.GetNumChildren(); i < count; i++)
		{
			IEntitySource child = m_ParentShapeSource.GetChild(i);
			typename type = child.GetClassName().ToType();
			if (!type || !type.IsInherited(RiverEntity))
				continue;

			float result;
			child.Get("SplineOffsetUp", result);
			return result;
		}

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! Cuts a length off the start
	//! \return false if nothing is left
	protected bool Trim(notnull array<vector> path, float length)
	{
		while (length > 0 && path.Count() > 1)
		{
			float part = vector.Distance(path[0], path[1]);
			if (part > length)
			{
				path[0] = path[0] + (path[1] - path[0]) * (length / part);
				length = 0;
			}
			else
			{
				path.RemoveOrdered(0);
				length = length - part;
			}
		}

		return path.Count() > 1;
	}

	//------------------------------------------------------------------------------------------------
	protected bool TrimEnd(notnull array<vector> path, float length)
	{
		while (length > 0 && path.Count() > 1)
		{
			int last = path.Count() - 1;
			float part = vector.Distance(path[last], path[last - 1]);
			if (part > length)
			{
				path[last] = path[last] + (path[last - 1] - path[last]) * (length / part);
				length = 0;
			}
			else
			{
				path.RemoveOrdered(last);
				length = length - part;
			}
		}

		return path.Count() > 1;
	}

	//------------------------------------------------------------------------------------------------
	//! Keeps only the points that make the line bend by more than the tolerance
	protected void Simplify(notnull array<vector> path, notnull array<vector> result)
	{
		int count = path.Count();
		array<bool> keep = {};
		for (int i = 0; i < count; i++)
		{
			keep.Insert(i == 0 || i == count - 1);
		}

		array<int> starts = { 0 };
		array<int> ends = { count - 1 };
		while (!starts.IsEmpty())
		{
			int top = starts.Count() - 1;
			int from = starts[top];
			int to = ends[top];
			starts.RemoveOrdered(top);
			ends.RemoveOrdered(top);

			vector way = path[to] - path[from];
			float square = Math.Max(vector.Dot(way, way), 0.000001);
			float farthest = m_fTolerance;
			int found = -1;
			for (int k = from + 1; k < to; k++)
			{
				vector there = path[k] - path[from];
				float share = Math.Clamp(vector.Dot(there, way) / square, 0, 1);
				vector miss = there - way * share;
				float missLength = miss.Length();
				if (missLength > farthest)
				{
					farthest = missLength;
					found = k;
				}
			}

			if (found < 0)
				continue;

			keep[found] = true;
			starts.Insert(from);
			ends.Insert(found);
			starts.Insert(found);
			ends.Insert(to);
		}

		foreach (int p, vector point : path)
		{
			if (keep[p])
				result.Insert(point);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! -180..180, positive = to the right
	protected float Turn(float yawFrom, float yawTo)
	{
		float result = yawTo - yawFrom;
		while (result > 180)
		{
			result = result - 360;
		}

		while (result < -180)
		{
			result = result + 360;
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	protected void Add(notnull array<ref GZ_ConcreteCanalPiece> list, string prefab, vector position, float yaw, float rise, float length = 0)
	{
		GZ_ConcreteCanalPiece piece = new GZ_ConcreteCanalPiece();
		piece.m_sPrefab = prefab;
		piece.m_vPosition = position;
		piece.m_fYaw = yaw;
		piece.m_fRise = rise;
		piece.m_fLength = length;
		list.Insert(piece);
	}

	//------------------------------------------------------------------------------------------------
	//! Corner pieces on the bends, then straight pieces between them. The slack from the fixed lengths disappears under the corner pieces; where there are none,
	//! two pieces overlap under a collar. The canal stops exactly at its ends
	//! \param[in] corners ends and bends of this stretch
	//! \param[in] coveredStart the piece before it reaches over its start
	//! \param[in] turnAfter another canal goes on at the end, turned by this [deg]
	protected void LayOut(notnull RandomGenerator random, notnull array<vector> corners, bool coveredStart, bool coveredEnd, float turnAfter)
	{
		int runs = corners.Count() - 1;
		bool goesOn = Math.AbsFloat(turnAfter) > 0.5;
		array<float> yaws = {};
		array<float> rises = {};
		array<float> lengths = {};
		for (int i = 0; i < runs; i++)
		{
			vector way = corners[i + 1] - corners[i];
			yaws.Insert(Math.Atan2(way[0], way[2]) * Math.RAD2DEG);
			rises.Insert(Math.Atan2(way[1], vector.DistanceXZ(corners[i + 1], corners[i])) * Math.RAD2DEG);
			lengths.Insert(way.Length());
			m_fLength += way.Length();
		}

		if (goesOn)
		{
			yaws.Insert(yaws[runs - 1] + turnAfter);
			rises.Insert(rises[runs - 1]);
		}

		// how far the corner pieces reach along the runs from each point
		array<float> reaches = { 0 };
		for (int corner = 1, bends = yaws.Count(); corner < bends; corner++)
		{
			float turn = Turn(yaws[corner - 1], yaws[corner]);
			float bend = Math.AbsFloat(turn);
			int best;
			foreach (int a, int angle : CORNER_ANGLES)
			{
				if (Math.AbsFloat(angle - bend) < Math.AbsFloat(CORNER_ANGLES[best] - bend))
					best = a;
			}

			if (bend > 95)
				PrintFormat("%1: the line turns by %2 degrees at %3, corner pieces go up to 90. Put a second point there", Label(), Math.Round(bend), corners[corner], level: LogLevel.WARNING);

			reaches.Insert(HALF_WIDTH * Math.Tan(CORNER_ANGLES[best] * 0.5 * Math.DEG2RAD) + CORNER_REACH);
			float rest = (bend - CORNER_ANGLES[best]) * 0.5;
			float rise = (rises[corner - 1] + rises[corner]) * 0.5;
			vector position = corners[corner];
			int odd = corner % 2;
			position[1] = position[1] + 0.003 * odd; // corner pieces close together overlap: no flicker

			// the models turn right; for a left bend the same one is seen from the other end
			if (turn >= 0)
				Add(m_aCornerPieces, CORNERS[best], position, yaws[corner - 1] + rest, rise);
			else
				Add(m_aCornerPieces, CORNERS[best], position, yaws[corner] + 180 + rest, -rise);
		}

		if (!goesOn)
			reaches.Insert(0);

		for (int run = 0; run < runs; run++)
		{
			float before = End(reaches[run], coveredStart && run == 0);
			float after = End(reaches[run + 1], coveredEnd && run == runs - 1);
			float slackBefore = Slack(reaches[run], coveredStart && run == 0);
			float slackAfter = Slack(reaches[run + 1], coveredEnd && run == runs - 1);
			float needed = lengths[run] - before - after;
			if (needed <= 0.01)
				continue; // the corner pieces meet

			float total = Math.Ceil(needed / SHORTEST - 0.0001) * SHORTEST;
			float over = total - needed;
			array<float> parts = {};
			while (total >= 3.999)
			{
				parts.Insert(4);
				total -= 4;
			}

			float part = 2;
			while (part > 0.49)
			{
				if (total > part - 0.001)
				{
					parts.InsertAt(part, random.RandInt(0, parts.Count() + 1));
					total -= part;
				}

				part = part * 0.5;
			}

			// what does not disappear under the corner pieces becomes an overlap inside the run, with a collar over it
			float lap = Math.Max(0, over - slackBefore - slackAfter);
			int collar = -1;
			if (lap > 0.005)
			{
				if (parts.Count() == 1 && parts[0] > 0.6)
				{
					float halved = parts[0] * 0.5;
					parts[0] = halved;
					parts.Insert(halved);
				}

				if (parts.Count() > 1)
					collar = random.RandInt(1, parts.Count());
			}

			float along = before;
			if (slackBefore + slackAfter > 0)
				along = before - (over - lap) * slackBefore / (slackBefore + slackAfter);

			vector step = (corners[run + 1] - corners[run]) * (1 / lengths[run]);
			foreach (int p, float piece : parts)
			{
				if (p == collar)
				{
					Add(m_aCornerPieces, CORNERS[0], corners[run] + step * (along - lap * 0.5) + Vector(0, 0.0015, 0), yaws[run], rises[run]);
					along -= lap;
				}

				string prefab = HALF;
				if (piece > 3)
					prefab = Pick(random, FOUR);
				else if (piece > 1.5)
					prefab = Pick(random, TWO);
				else if (piece > 0.75)
					prefab = ONE;

				// turned round every now and then, so that few pieces look alike
				if (random.RandInt(0, 2) == 0)
					Add(m_aStraight, prefab, corners[run] + step * along, yaws[run], rises[run], piece);
				else
					Add(m_aStraight, prefab, corners[run] + step * (along + piece), yaws[run] + 180, -rises[run], piece);

				along += piece;
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Length at the end of a run that needs no straight piece, negative = the straight piece has to go on under the next one
	protected float End(float reach, bool covered)
	{
		if (reach > 0)
			return reach - LAP;

		if (covered)
			return -LAP;

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! How much further a straight piece may go there without coming out in the channel
	protected float Slack(float reach, bool covered)
	{
		if (reach > 0 || covered)
			return CORNER_REACH - LAP - 0.04;

		return 0;
	}

	//------------------------------------------------------------------------------------------------
	//! \return false if a side of the canal is off the terrain
	protected bool MeasureGround(WorldEditorAPI api)
	{
		foreach (array<vector> corners : m_aParts)
		{
			if (!MeasurePart(api, corners))
				return false;
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Foundation blocks where the ground is lower than the canal's foot
	//! \return false if a side of the canal is off the terrain
	protected bool MeasurePart(WorldEditorAPI api, notnull array<vector> corners)
	{
		int layers = Math.Floor(m_fFoundation / BLOCK_HEIGHT);
		for (int run = 1, count = corners.Count(); run < count; run++)
		{
			vector way = corners[run] - corners[run - 1];
			float length = way.Length();
			vector step = way * (1 / length);
			vector right = Vector(step[2], 0, -step[0]);
			right.Normalize();
			float yaw = Math.Atan2(way[0], way[2]) * Math.RAD2DEG;
			float rise = Math.Atan2(way[1], vector.DistanceXZ(corners[run], corners[run - 1])) * Math.RAD2DEG;

			// half a kerb's width past both ends, so that the blocks close the corners too
			float span = length + 2 * HALF_WIDTH;
			int blocks = Math.Max(1, Math.Ceil(span / BLOCK_LENGTH));
			float distance;
			if (blocks > 1)
				distance = (span - BLOCK_LENGTH) / (blocks - 1);

			for (int b = 0; b < blocks; b++)
			{
				float start = b * distance - HALF_WIDTH;
				float lowest = 1000;
				float highest = -1000;
				for (int s = 0; s <= 2; s++)
				{
					vector middle = corners[run - 1] + step * (start + s * 0.5 * BLOCK_LENGTH);
					for (int side = -1; side <= 1; side++)
					{
						float ground;
						vector place = middle + right * (side * HALF_WIDTH);
						if (!api.TryGetTerrainSurfaceY(place[0], place[2], ground))
						{
							PrintFormat("%1: the canal leaves the terrain at %2, nothing was placed", Label(), place, level: LogLevel.WARNING);
							return false;
						}

						lowest = Math.Min(lowest, ground - middle[1]);
						highest = Math.Max(highest, ground - middle[1]);
					}
				}

				if (highest > KERB)
					m_fBuried += length / blocks;

				float missing = -lowest - FOOT + 0.05;
				if (missing <= 0)
					continue;

				int wanted = Math.Ceil(missing / BLOCK_HEIGHT);
				if (wanted > layers)
				{
					m_fHanging += length / blocks;
					wanted = layers;
				}

				int oddBlock = b % 2;
				int oddRun = run % 2;
				for (int layer = 0; layer < wanted; layer++)
				{
					vector position = corners[run - 1] + step * start;
					position[1] = position[1] - FOOT + 0.05 - layer * (BLOCK_HEIGHT - 0.03) - 0.008 * oddBlock - 0.004 * oddRun;
					Add(m_aBlocks, BLOCK, position, yaw, rise);
				}
			}
		}

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected override void DrawPreview()
	{
		int white = ARGB(255, 255, 255, 255);
		int yellow = ARGB(255, 255, 210, 0);
		int brown = ARGB(255, 170, 100, 40);
		vector up = Vector(0, KERB + 0.02, 0);
		foreach (array<vector> corners : m_aParts)
		{
			for (int i = 1, count = corners.Count(); i < count; i++)
			{
				vector way = corners[i] - corners[i - 1];
				vector right = Vector(way[2], 0, -way[0]);
				right.Normalize();
				for (int side = -1; side <= 1; side += 2)
				{
					m_PreviewShapes.AddLine(corners[i - 1] + right * (side * HALF_WIDTH) + up, corners[i] + right * (side * HALF_WIDTH) + up, white);
				}
			}
		}

		foreach (GZ_ConcreteCanalPiece own : m_aOwnPieces)
		{
			m_PreviewShapes.AddLine(own.m_vPosition + up, own.m_vPosition + up * 6, ARGB(255, 60, 200, 255));
		}

		foreach (GZ_ConcreteCanalPiece corner : m_aCornerPieces)
		{
			m_PreviewShapes.AddLine(corner.m_vPosition + up, corner.m_vPosition + up * 4, yellow);
		}

		foreach (GZ_ConcreteCanalPiece block : m_aBlocks)
		{
			vector end = block.m_vPosition + Vector(Math.Sin(block.m_fYaw * Math.DEG2RAD), 0, Math.Cos(block.m_fYaw * Math.DEG2RAD)) * BLOCK_LENGTH;
			m_PreviewShapes.AddLine(block.m_vPosition - Vector(0, BLOCK_HEIGHT, 0), end - Vector(0, BLOCK_HEIGHT, 0), brown);
			m_PreviewShapes.AddLine(block.m_vPosition, block.m_vPosition - Vector(0, BLOCK_HEIGHT, 0), brown);
		}
	}

	//------------------------------------------------------------------------------------------------
	protected override void Report()
	{
		PrintFormat("%1: %2 m, %3 straight pieces, %4 corner pieces, %5 foundation blocks, %6 own pieces; %7 left out under the ground", Label(), Math.Round(m_fLength), m_aStraight.Count(), m_aCornerPieces.Count(), m_aBlocks.Count(), m_aOwnPieces.Count(), m_iBuried, level: LogLevel.NORMAL);
		if (m_fHanging > 1)
			PrintFormat("%1: along %2 m the ground is lower than the foundation reaches. Raise Foundation, or move the line", Label(), Math.Round(m_fHanging), level: LogLevel.WARNING);

		if (m_fBuried > 1)
			PrintFormat("%1: along %2 m the ground is higher than the kerb and covers the canal", Label(), Math.Round(m_fBuried), level: LogLevel.WARNING);

		ReportWater();
	}

	//------------------------------------------------------------------------------------------------
	//! The channel has one width: says where the river is set wider and would come out of the walls
	protected void ReportWater()
	{
		for (int i = 0, count = m_ParentShapeSource.GetNumChildren(); i < count; i++)
		{
			IEntitySource child = m_ParentShapeSource.GetChild(i);
			typename type = child.GetClassName().ToType();
			if (!type || !type.IsInherited(RiverEntity))
				continue;

			float width;
			child.Get("Width", width);
			if (width > WATER_WIDTH)
				PrintFormat("%1: the river is %2 m wide, the channel holds 0.5 m. Set Width of the river to 0.5", Label(), width, level: LogLevel.WARNING);
		}

		BaseContainerList points = m_ParentShapeSource.GetObjectArray("Points");
		if (!points)
			return;

		for (int p = 0; p < points.Count(); p++)
		{
			BaseContainerList dataList = points.Get(p).GetObjectArray("Data");
			for (int d = 0; dataList && d < dataList.Count(); d++)
			{
				BaseContainer data = dataList.Get(d);
				if (data.GetClassName() != "RiverPointData" || !data.IsVariableSet("WidthOverride"))
					continue;

				float fixedWidth;
				data.Get("FixedWidth", fixedWidth);
				if (fixedWidth > WATER_WIDTH)
					PrintFormat("%1: point %2 of the line sets the river to %3 m, the channel holds 0.5 m: water shows outside the walls there, unless a wider piece like the weir adapter stands there", Label(), p, fixedWidth, level: LogLevel.WARNING);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	protected override void Dress(WorldEditorAPI api)
	{
		IEntitySource source = api.EntityToSource(this);

		api.BeginEditSequence(source);
		DeleteAllChildren();
		int placed = PlaceAll(api, source, m_aBlocks);
		placed += PlaceAll(api, source, m_aStraight);
		placed += PlaceAll(api, source, m_aCornerPieces);
		placed += PlaceAll(api, source, m_aOwnPieces);
		api.EndEditSequence(source);

		PrintFormat("%1: placed %2 of %3 pieces", Label(), placed, m_aBlocks.Count() + m_aStraight.Count() + m_aCornerPieces.Count() + m_aOwnPieces.Count(), level: LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	protected int PlaceAll(WorldEditorAPI api, IEntitySource source, notnull array<ref GZ_ConcreteCanalPiece> pieces)
	{
		int result;
		foreach (GZ_ConcreteCanalPiece piece : pieces)
		{
			IEntitySource placed = Spawn(api, source, piece.m_sPrefab, piece.m_vPosition, piece.m_fYaw, 1, piece.m_fRise);
			if (!placed)
				continue;

			result++;
			if (Math.AbsFloat(piece.m_fRise) < 0.05)
				continue;

			// look at how it really stands: its front has to be up when it climbs
			IEntity instance = api.SourceToEntity(placed);
			if (!instance)
				continue;

			vector transform[4];
			instance.GetWorldTransform(transform);
			if (transform[2][1] * piece.m_fRise < 0)
				api.SetVariableValue(placed, null, "angles", string.Format("%1 %2 0", -piece.m_fRise, piece.m_fYaw - GetYawPitchRoll()[0]));
		}

		return result;
	}

#endif // WORKBENCH
}
