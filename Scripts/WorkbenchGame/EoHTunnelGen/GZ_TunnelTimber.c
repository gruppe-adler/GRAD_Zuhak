#ifdef WORKBENCH
//! Timbering (the generator's "Timbered" setting): which prefab each corridor piece of a finished layout is placed as.
//! The layout is planned with the plain pieces; only at placing does a piece that has timbered copies get one of them:
//!   <piece>_Sup / _SupLamp    frames, wall detail and the cable on the right wall seen from the piece's origin
//!   <piece>_SupL / _SupLampL  the same with the cable on the left
//! The cable keeps to one wall along a run: where one piece's end meets the next one's origin both take the same side,
//! where origin meets origin (or end meets end) they take opposite ones.
class GZ_TunnelTimber
{
	protected static const float JOINED = 0.3;		// openings closer than this are one joint

	//------------------------------------------------------------------------------------------------
	//! "TT_Curve_5_SupLampL" -> "TT_Curve_5"; any other name as it is
	static string Stem(string name)
	{
		array<string> suffixes = {"_SupLampL", "_SupLamp", "_SupL", "_Sup"};
		foreach (string suffix : suffixes)
		{
			if (name.EndsWith(suffix))
				return name.Substring(0, name.Length() - suffix.Length());
		}

		return name;
	}

	//------------------------------------------------------------------------------------------------
	static bool IsTimbered(string name)
	{
		return Stem(name) != name;
	}

	//------------------------------------------------------------------------------------------------
	//! The neighbour's cable side: flipped where the two pieces point opposite ways along the run
	protected static int NextSide(int side, bool flip)
	{
		if (flip)
			return 1 - side;

		return side;
	}

	//------------------------------------------------------------------------------------------------
	//! Fills prefabs with one prefab per placed piece of the layout (the piece's own where it isn't timbered) and returns
	//! a line saying what was done. lampEvery: a lamp on every Nth piece along a run, 0 for none
	static string Choose(GZ_TunnelCatalog catalog, GZ_TunnelLayout layout, int lampEvery, array<ResourceName> prefabs)
	{
		int count = layout.m_aPlaced.Count();
		array<string> stems = {};		// empty: not part of a run
		array<vector> origins = {};
		array<vector> ends = {};
		array<int> sides = {};			// -1 not decided yet, 0 cable on the right, 1 on the left
		array<bool> asIs = {};			// in the world already, or asked for by name: its prefab and side stay
		array<bool> seen = {};
		prefabs.Clear();

		foreach (int i, GZ_TunnelPlaced placed : layout.m_aPlaced)
		{
			GZ_TunnelPieceDef piece = catalog.m_aPieces[placed.m_iPiece];
			prefabs.Insert(piece.m_sPrefab);

			bool inWorld = i == 0 || placed.m_iPin >= 0;
			bool timbered = IsTimbered(piece.m_sName);
			string stem = Stem(piece.m_sName);
			if (!timbered && (inWorld || !catalog.Find(stem + "_Sup")))
				stem = "";

			array<vector> openings = {};
			openings.Clear();
			foreach (GZ_TunnelSocketDef socket : piece.m_aSockets)
			{
				if (socket.m_iRole == GZ_TunnelRole.PATH)
					openings.Insert(socket.m_vPos);
			}

			vector origin = placed.m_vPos;
			vector farEnd = placed.m_vPos;
			if (openings.Count() == 2)
			{
				// the origin end is the opening at the piece's own origin
				int first = 0;
				if (openings[1].Length() < openings[0].Length())
					first = 1;

				origin = placed.m_vPos + GZ_TunnelGrower.Rot(openings[first], placed.m_fYaw);
				farEnd = placed.m_vPos + GZ_TunnelGrower.Rot(openings[1 - first], placed.m_fYaw);
			}
			else
			{
				stem = "";
			}

			int side = -1;
			if (timbered)
			{
				side = 0;
				if (piece.m_sName.EndsWith("L"))
					side = 1;
			}

			stems.Insert(stem);
			origins.Insert(origin);
			ends.Insert(farEnd);
			sides.Insert(side);
			asIs.Insert(timbered);
			seen.Insert(false);
		}

		// Which pieces meet which, and whether the side flips there
		array<ref array<int>> links = {};
		array<ref array<bool>> flips = {};
		for (int a = 0; a < count; a++)
		{
			links.Insert(new array<int>());
			flips.Insert(new array<bool>());
		}

		for (int one = 0; one < count; one++)
		{
			if (stems[one].IsEmpty())
				continue;

			for (int two = one + 1; two < count; two++)
			{
				if (stems[two].IsEmpty())
					continue;

				bool joined = false;
				bool flip = false;
				if (vector.Distance(ends[one], origins[two]) < JOINED || vector.Distance(origins[one], ends[two]) < JOINED)
				{
					joined = true;
				}
				else if (vector.Distance(origins[one], origins[two]) < JOINED || vector.Distance(ends[one], ends[two]) < JOINED)
				{
					joined = true;
					flip = true;
				}

				if (!joined)
					continue;

				links[one].Insert(two);
				flips[one].Insert(flip);
				links[two].Insert(one);
				flips[two].Insert(flip);
			}
		}

		// Run by run: first from pieces whose side is already given, then from loose ends, then whatever is left
		int walked = 0;
		int done = 0;
		int lamps = 0;
		int left = 0;
		int missing = 0;
		bool owed = false;
		for (int pass = 0; pass < 3; pass++)
		{
			for (int root = 0; root < count; root++)
			{
				if (stems[root].IsEmpty() || seen[root])
					continue;

				if (pass == 0 && !asIs[root])
					continue;

				if (pass == 1 && links[root].Count() > 1)
					continue;

				if (sides[root] < 0)
					sides[root] = 0;

				array<int> stack = {};
				stack.Clear();
				stack.Insert(root);
				while (!stack.IsEmpty())
				{
					int at = stack[stack.Count() - 1];
					stack.Remove(stack.Count() - 1);
					if (seen[at])
						continue;

					seen[at] = true;
					foreach (int n, int next : links[at])
					{
						if (seen[next])
							continue;

						if (!asIs[next])
							sides[next] = NextSide(sides[at], flips[at][n]);

						stack.Insert(next);
					}

					// a lamp that falls on a piece without a lamp copy goes to the next one
					if (lampEvery > 0 && walked % lampEvery == 1 % lampEvery)
						owed = true;

					walked++;
					if (asIs[at])
						continue;

					string wall = "";
					if (sides[at] == 1)
						wall = "L";

					GZ_TunnelPieceDef choice = null;
					bool lit = false;
					if (owed)
					{
						choice = catalog.Find(stems[at] + "_SupLamp" + wall);
						lit = choice != null;
					}

					if (!choice)
						choice = catalog.Find(stems[at] + "_Sup" + wall);

					if (!choice)
					{
						missing++;
						continue;
					}

					prefabs[at] = choice.m_sPrefab;
					done++;
					if (lit)
					{
						lamps++;
						owed = false;
					}

					if (sides[at] == 1)
						left++;
				}
			}
		}

		// Joints where the cable still crosses over (a loop, or two given pieces that disagree)
		int crossings = 0;
		for (int from = 0; from < count; from++)
		{
			foreach (int m, int to : links[from])
			{
				if (to > from && sides[to] != NextSide(sides[from], flips[from][m]))
					crossings++;
			}
		}

		string report = string.Format("timbered: %1 pieces (%2 with the cable on the left), %3 lamps, cable crosses over at %4 joints", done, left, lamps, crossings);
		Print("GZ_TunnelGen: " + report);
		if (done == 0 || missing > 0)
		{
			Print(string.Format("GZ_TunnelGen: %1 pieces stayed plain because the catalog lacks their timbered copy. If the catalog is older than the prefabs, use Rebuild catalog", missing), LogLevel.WARNING);
			report += string.Format("\n%1 pieces stayed plain for lack of a timbered copy in the catalog (Rebuild catalog)", missing);
		}

		return report;
	}
}
#endif
