#ifdef WORKBENCH
//! One cross-section of the planned bed
class GZ_RiverBedStation
{
	vector m_vCentre;		// middle of the water, height = the new water surface (world)
	vector m_vRight;		// flat, to the right looking downstream
	float m_fOldWater;		// water surface before
	float m_fDepth;			// at the deepest place
	float m_fRight;			// from the middle to the water's edge
	float m_fLeft;
	float m_fDeepest;		// where the deepest place lies: -0.45 left .. 0.45 right
	float m_fBend;			// degrees per 10 m, positive turns right
	float m_fFade;			// 0 at both ends of the stretch, so it joins the ground that stays
	float m_fEnds;			// the same over a longer distance: no fill where another river comes in
	float m_fStrip;			// half width of the river's strip: the water can't be wider
}

//! Shapes the ground under a river: pools and riffles, uneven edges, one steep and one flat bank, water that never climbs.
//! Used by the river reach generator on a click. The heights are written into the terrain itself; the old ones go into a
//! file first, so they can be put back
class GZ_RiverBed
{
	protected static const string FOLDER = "$profile:GZ_RiverBed";
	protected static const float MARGIN = 3;			//!< [m] ground this far beside the strip can still change
	protected static const float LEAST = 0.02;			//!< [m] smaller changes are left out
	protected static const float FILL_IN_WATER = 0.3;	//!< [m] the bottom is raised at most this much
	protected static const float HOLE = 1;				//!< [m] deeper places were dug on purpose and are not filled
	protected static const float BANK_SLOPE = 0.9;		//!< height per metre, steepest bank on straights

	ref array<ref GZ_RiverBedStation> m_aStations = {};
	float m_fMaxCut = 1;
	float m_fMaxFill = 0.6;
	int m_iSeed;

	string m_sBackup;			//!< file with the old heights, set by Write
	int m_iCells;
	float m_fCut;				//!< [m³]
	float m_fFill;
	float m_fDeepestCut;
	float m_fHighestFill;

	protected float m_fUnit;
	protected int m_iTilesX;
	protected int m_iTilesZ;
	protected int m_iSizeX;		//!< cells per tile
	protected int m_iSizeZ;
	protected float m_fOriginX;
	protected float m_fOriginZ;

	//------------------------------------------------------------------------------------------------
	//! Slow noise 0..1
	protected float Noise(float along, int row, float size)
	{
		float at = along / size + 100;
		int cell = Math.Floor(at);
		float share = at - cell;
		share = share * share * (3 - 2 * share);
		return Math.Lerp(Hash(cell, row), Hash(cell + 1, row), share);
	}

	//------------------------------------------------------------------------------------------------
	protected float Hash(int cell, int row)
	{
		float value = Math.Sin(cell * 12.9898 + row * 78.233 + m_iSeed * 0.317) * 4375.85;
		return value - Math.Floor(value);
	}

	//------------------------------------------------------------------------------------------------
	static array<float> Smooth(notnull array<float> values, int reach)
	{
		array<float> result = {};
		int last = values.Count() - 1;
		for (int i = 0; i <= last; i++)
		{
			float sum = 0;
			int from = Math.Max(i - reach, 0);
			int to = Math.Min(i + reach, last);
			for (int j = from; j <= to; j++)
			{
				sum += values[j];
			}

			result.Insert(sum / (to - from + 1));
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! The closest heights that never rise downstream; first and last keep theirs unless the last is the higher one
	static array<float> NeverUphill(notnull array<float> water)
	{
		array<float> sums = {};
		array<int> counts = {};
		foreach (float height : water)
		{
			sums.Insert(height);
			counts.Insert(1);
			int top = sums.Count() - 1;
			while (top > 0 && sums[top] / counts[top] > sums[top - 1] / counts[top - 1])
			{
				sums[top - 1] = sums[top - 1] + sums[top];
				counts[top - 1] = counts[top - 1] + counts[top];
				sums.Remove(top);
				counts.Remove(top);
				top--;
			}
		}

		float highest = water[0];
		float lowest = Math.Min(water[water.Count() - 1], highest);
		array<float> result = {};
		foreach (int block, float sum : sums)
		{
			for (int n = 0; n < counts[block]; n++)
			{
				result.Insert(Math.Clamp(sum / counts[block], lowest, highest));
			}
		}

		return result;
	}

	//------------------------------------------------------------------------------------------------
	//! Works out the new water line and the shape of every cross-section, changes nothing
	//! \param[in] middles the river's own line at every station: its strip lies around it
	//! \param[in] step distance of the stations
	void Plan(notnull array<ref GZ_RiverStation> river, notnull array<vector> middles, notnull array<float> strips, float step, float poolDepth, float riffleDepth, float width, float variation)
	{
		m_aStations.Clear();
		int count = river.Count();
		int last = count - 1;
		array<float> water = {};
		array<float> xs = {};
		array<float> zs = {};
		array<float> bends = {};
		float usual;
		int wet;
		foreach (GZ_RiverStation measured : river)
		{
			water.Insert(measured.m_vCentre[1]);
			xs.Insert(measured.m_vCentre[0]);
			zs.Insert(measured.m_vCentre[2]);
			bends.Insert(measured.m_fBend);
			if (measured.m_fHalfWidth > 0)
			{
				usual += measured.m_fHalfWidth;
				wet++;
			}
		}

		if (wet > 0)
			usual = usual / wet;
		else
			usual = 0.5 * strips[0];

		array<float> level = NeverUphill(water);
		bends = Smooth(bends, 2);
		array<float> smoothX = Smooth(Smooth(xs, 2), 2);
		array<float> smoothZ = Smooth(Smooth(zs, 2), 2);
		array<float> depths = {};
		array<float> halves = {};
		int around = Math.Ceil(20 / step);
		for (int i = 0; i < count; i++)
		{
			// the width the water has around here, dry places left out
			array<float> near = {};
			for (int n = Math.Max(i - around, 0); n <= Math.Min(i + around, last); n++)
			{
				if (river[n].m_fHalfWidth > 0)
					near.Insert(river[n].m_fHalfWidth);
			}

			float half = usual;
			if (!near.IsEmpty())
			{
				near.Sort();
				half = near[near.Count() / 2];
			}

			float depth = riffleDepth;
			float share = 1.12;
			if (river[i].m_iKind == GZ_RiverReachKind.POOL)
			{
				depth = Math.Max(Math.Min(poolDepth, 0.2 + 0.22 * half), riffleDepth);
				share = 1;
			}
			else if (river[i].m_iKind == GZ_RiverReachKind.RAPID)
			{
				depth = 1.25 * riffleDepth;
				share = 0.82;
			}

			depths.Insert(depth);
			halves.Insert(half * width * share * (1 + 2 * variation * (Noise(i * step, 71, 16) - 0.5)));
		}

		depths = Smooth(Smooth(depths, 2), 2);
		halves = Smooth(halves, 2);
		float wobble = Math.Min(1, 2 * variation);
		for (int s = 0; s < count; s++)
		{
			GZ_RiverBedStation station = new GZ_RiverBedStation();
			float x = smoothX[s];
			float z = smoothZ[s];
			if (s < 4 || s > last - 4)
			{
				x = xs[s];
				z = zs[s];
			}

			station.m_vCentre = Vector(x, level[s], z);
			station.m_fOldWater = water[s];
			station.m_fDepth = depths[s];
			station.m_fStrip = strips[s];
			station.m_fBend = bends[s];
			station.m_fDeepest = -0.45 * Math.Clamp(bends[s] / 12, -1, 1); // the outside of the bend

			float along = s * step;
			float half = Math.Clamp(halves[s], 0.9, Math.Max(0.94 * strips[s] - vector.DistanceXZ(station.m_vCentre, middles[s]), 0.9));
			float rough = 0.9 * (Noise(along, 72, 7) - 0.5) + 0.6 * (Noise(along, 73, 3.5) - 0.5);
			station.m_fRight = Math.Min(half * (1 + wobble * rough), 0.96 * strips[s]);
			rough = 0.9 * (Noise(along, 74, 7) - 0.5) + 0.6 * (Noise(along, 75, 3.5) - 0.5);
			station.m_fLeft = Math.Min(half * (1 + wobble * rough), 0.96 * strips[s]);

			float toEnd = Math.Min(along, (last - s) * step);
			float fade = Math.Clamp(toEnd / 8, 0, 1);
			station.m_fFade = fade * fade * (3 - 2 * fade);
			station.m_fEnds = Math.Clamp((toEnd - 15) / 10, 0, 1);
			m_aStations.Insert(station);
		}

		for (int r = 0; r < count; r++)
		{
			vector flow = m_aStations[Math.Min(r + 1, last)].m_vCentre - m_aStations[Math.Max(r - 1, 0)].m_vCentre;
			flow[1] = 0;
			flow.Normalize();
			m_aStations[r].m_vRight = Vector(flow[2], 0, -flow[0]);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! How far the ground has to move at a place
	//! \param[in] from first station that can be the closest
	//! \param[in] to last one
	protected float ChangeAt(float x, float z, float ground, int from, int to)
	{
		float closest = 1000000;
		float at;
		float aside;
		int upper = -1;
		for (int i = from; i < to; i++)
		{
			vector start = m_aStations[i].m_vCentre;
			vector end = m_aStations[i + 1].m_vCentre;
			float partX = end[0] - start[0];
			float partZ = end[2] - start[2];
			float square = partX * partX + partZ * partZ;
			if (square < 0.0001)
				continue;

			float share = Math.Clamp(((x - start[0]) * partX + (z - start[2]) * partZ) / square, 0, 1);
			float missX = x - start[0] - share * partX;
			float missZ = z - start[2] - share * partZ;
			float miss = missX * missX + missZ * missZ;
			if (miss >= closest)
				continue;

			closest = miss;
			upper = i;
			at = share;
			aside = Math.Sqrt(miss);
			if (missX * partZ - missZ * partX < 0)
				aside = -aside;
		}

		if (upper < 0)
			return 0;

		GZ_RiverBedStation above = m_aStations[upper];
		GZ_RiverBedStation below = m_aStations[upper + 1];
		float strip = Math.Lerp(above.m_fStrip, below.m_fStrip, at);
		float distance = Math.AbsFloat(aside);
		if (distance > strip + MARGIN)
			return 0;

		float half = Math.Lerp(above.m_fLeft, below.m_fLeft, at);
		float side = -1;
		if (aside > 0)
		{
			half = Math.Lerp(above.m_fRight, below.m_fRight, at);
			side = 1;
		}

		float water = Math.Lerp(above.m_vCentre[1], below.m_vCentre[1], at);
		float ends = Math.Lerp(above.m_fEnds, below.m_fEnds, at);
		float change = 0;
		if (distance <= half)
		{
			float deepest = Math.Lerp(above.m_fDeepest, below.m_fDeepest, at);
			float across = aside / half - deepest;
			if (across > 0)
				across = across / (1 - deepest);
			else
				across = -across / (1 + deepest);

			float bottom = water - Math.Lerp(above.m_fDepth, below.m_fDepth, at) * (1 - Math.Pow(Math.Min(across, 1), 2.2));
			if (bottom < ground)
				change = bottom - ground;
			else if (water - ground < HOLE)
				change = Math.Min(bottom - ground, FILL_IN_WATER) * ends;
		}
		else
		{
			float out01 = distance - half;
			float outside = Math.Clamp(-side * Math.Lerp(above.m_fBend, below.m_fBend, at) / 12, -1, 1);
			float steepest = BANK_SLOPE + 0.5 * outside;
			float cap = water + 0.03 + steepest * out01;
			float least = water + Math.Min(0.04 + 0.12 * out01, 0.25);
			if (ground > cap)
				change = (cap - ground) * Math.Clamp((2 - out01) / 1.5, 0, 1);
			else if (ground < least && distance < strip + 1)
				change = (least - ground) * ends; // low ground beside the planned edge would be under water
		}

		return Math.Clamp(change * Math.Lerp(above.m_fFade, below.m_fFade, at), -m_fMaxCut, m_fMaxFill);
	}

	//------------------------------------------------------------------------------------------------
	//! Reads how the terrain is cut into tiles and proves it on real heights: nothing is written on a guess
	protected bool ReadGrid(WorldEditorAPI api, vector place)
	{
		m_fUnit = api.GetTerrainUnitScale();
		m_iTilesX = api.GetTerrainTilesX();
		m_iTilesZ = api.GetTerrainTilesY();
		if (m_fUnit <= 0 || m_iTilesX < 1 || m_iTilesZ < 1)
			return false;

		m_iSizeX = api.GetTerrainResolutionX() / m_iTilesX;
		m_iSizeZ = api.GetTerrainResolutionY() / m_iTilesZ;
		vector boundsMin;
		vector boundsMax;
		WorldEditor editor = Workbench.GetModule(WorldEditor);
		if (!editor || !editor.GetTerrainBounds(boundsMin, boundsMax))
			return false;

		m_fOriginX = boundsMin[0];
		m_fOriginZ = boundsMin[2];
		int tileX = Math.Floor((place[0] - m_fOriginX) / (m_fUnit * m_iSizeX));
		int tileZ = Math.Floor((place[2] - m_fOriginZ) / (m_fUnit * m_iSizeZ));
		array<float> heights = {};
		if (!api.GetTerrainSurfaceTile(0, tileX, tileZ, heights) || heights.Count() != m_iSizeX * m_iSizeZ)
		{
			PrintFormat("GZ river bed: tile %1 %2 gives %3 heights, expected %4 x %5", tileX, tileZ, heights.Count(), m_iSizeX, m_iSizeZ, level: LogLevel.WARNING);
			return false;
		}

		float worst;
		for (int z = 1; z < m_iSizeZ; z += 5)
		{
			for (int x = 1; x < m_iSizeX; x += 5)
			{
				float real = api.GetTerrainSurfaceY(m_fOriginX + (tileX * m_iSizeX + x) * m_fUnit, m_fOriginZ + (tileZ * m_iSizeZ + z) * m_fUnit);
				worst = Math.Max(worst, Math.AbsFloat(real - heights[z * m_iSizeX + x]));
			}
		}

		PrintFormat("GZ river bed: terrain grid %1 m, %2 x %3 tiles of %4 x %5 heights, starts at %6 %7; heights read back within %8 m", m_fUnit, m_iTilesX, m_iTilesZ, m_iSizeX, m_iSizeZ, m_fOriginX, m_fOriginZ, worst, level: LogLevel.NORMAL);
		return worst < 0.03;
	}

	//------------------------------------------------------------------------------------------------
	//! Moves the ground
	//! \param[in] extra lines for the backup file about anything else that changes with it
	//! \return false if nothing was changed; the reason is in the log
	bool Write(WorldEditorAPI api, notnull array<string> extra)
	{
		m_iCells = 0;
		m_fCut = 0;
		m_fFill = 0;
		m_fDeepestCut = 0;
		m_fHighestFill = 0;
		if (m_aStations.Count() < 2 || !ReadGrid(api, m_aStations[m_aStations.Count() / 2].m_vCentre))
		{
			Print("GZ river bed: could not match the terrain grid, nothing changed", LogLevel.WARNING);
			return false;
		}

		FileIO.MakeDirectory(FOLDER);
		string path = string.Format("%1/bed_%2_%3.txt", FOLDER, System.GetUnixTime(), Math.RandomInt(0, 10000));
		FileHandle file = FileIO.OpenFile(path, FileMode.WRITE);
		if (!file)
		{
			PrintFormat("GZ river bed: can't write the backup %1, nothing changed", path, level: LogLevel.WARNING);
			return false;
		}

		foreach (string line : extra)
		{
			file.WriteLine(line);
		}

		// which stations reach into which tile
		map<int, int> firsts = new map<int, int>();
		map<int, int> lasts = new map<int, int>();
		float tileX = m_fUnit * m_iSizeX;
		float tileZ = m_fUnit * m_iSizeZ;
		foreach (int s, GZ_RiverBedStation station : m_aStations)
		{
			float reach = station.m_fStrip + MARGIN + 3;
			int fromX = Math.Max(Math.Floor((station.m_vCentre[0] - reach - m_fOriginX) / tileX), 0);
			int toX = Math.Min(Math.Floor((station.m_vCentre[0] + reach - m_fOriginX) / tileX), m_iTilesX - 1);
			int fromZ = Math.Max(Math.Floor((station.m_vCentre[2] - reach - m_fOriginZ) / tileZ), 0);
			int toZ = Math.Min(Math.Floor((station.m_vCentre[2] + reach - m_fOriginZ) / tileZ), m_iTilesZ - 1);
			for (int tz = fromZ; tz <= toZ; tz++)
			{
				for (int tx = fromX; tx <= toX; tx++)
				{
					int key = tz * m_iTilesX + tx;
					if (!firsts.Contains(key))
						firsts.Insert(key, s);

					lasts.Set(key, s);
				}
			}
		}

		array<int> tiles = {};
		array<ref array<float>> newHeights = {};
		foreach (int tile, int first : firsts)
		{
			int column = tile % m_iTilesX;
			int row = tile / m_iTilesX;
			array<float> heights = {};
			if (!api.GetTerrainSurfaceTile(0, column, row, heights))
				continue;

			int from = Math.Max(first - 1, 0);
			int to = Math.Min(lasts.Get(tile) + 1, m_aStations.Count() - 1);
			bool changed = false;
			for (int cz = 0; cz < m_iSizeZ; cz++)
			{
				for (int cx = 0; cx < m_iSizeX; cx++)
				{
					int cell = cz * m_iSizeX + cx;
					int gridX = column * m_iSizeX + cx;
					int gridZ = row * m_iSizeZ + cz;
					float old = heights[cell];
					float change = ChangeAt(m_fOriginX + gridX * m_fUnit, m_fOriginZ + gridZ * m_fUnit, old, from, to);
					if (Math.AbsFloat(change) < LEAST)
						continue;

					heights[cell] = old + change;
					file.WriteLine(string.Format("H %1 %2 %3 %4", gridX, gridZ, old, old + change));
					changed = true;
					m_iCells++;
					if (change < 0)
						m_fCut -= change * m_fUnit * m_fUnit;
					else
						m_fFill += change * m_fUnit * m_fUnit;

					m_fDeepestCut = Math.Max(m_fDeepestCut, -change);
					m_fHighestFill = Math.Max(m_fHighestFill, change);
				}
			}

			if (changed)
			{
				tiles.Insert(tile);
				newHeights.Insert(heights);
			}
		}

		file.Close();
		m_sBackup = path;
		if (tiles.IsEmpty())
		{
			Print("GZ river bed: the bed already has this shape, no ground moved", LogLevel.NORMAL);
			return true;
		}

		return Put(api, tiles, newHeights, "River bed");
	}

	//------------------------------------------------------------------------------------------------
	protected bool Put(WorldEditorAPI api, notnull array<int> tiles, notnull array<ref array<float>> heights, string action)
	{
		if (!api.BeginTerrainAction(action))
			Print("GZ river bed: the editor did not open a terrain action, Ctrl+Z may not undo this", LogLevel.WARNING);

		int failed;
		foreach (int i, int tile : tiles)
		{
			if (!api.SetTerrainSurfaceTile(0, tile % m_iTilesX, tile / m_iTilesX, heights[i]))
				failed++;
		}

		api.EndTerrainAction(action);
		if (failed > 0)
			PrintFormat("GZ river bed: %1 of %2 terrain tiles could not be written", failed, tiles.Count(), level: LogLevel.WARNING);

		return failed < tiles.Count();
	}

	//------------------------------------------------------------------------------------------------
	//! Puts the ground back the way the backup has it. Places changed by hand since then stay as they are
	//! \param[out] others the lines of the backup that are not heights
	bool Restore(WorldEditorAPI api, string path, vector place, notnull array<string> others)
	{
		FileHandle file = FileIO.OpenFile(path, FileMode.READ);
		if (!file)
		{
			PrintFormat("GZ river bed: the backup %1 is not on this computer. Take the terrain from git instead", path, level: LogLevel.WARNING);
			return false;
		}

		if (!ReadGrid(api, place))
		{
			file.Close();
			Print("GZ river bed: could not match the terrain grid, nothing changed", LogLevel.WARNING);
			return false;
		}

		map<int, ref array<float>> grid = new map<int, ref array<float>>();
		array<int> tiles = {};
		int back;
		int kept;
		string line;
		while (file.ReadLine(line) >= 0)
		{
			array<string> parts = {};
			line.Split(" ", parts, true);
			if (parts.Count() != 5 || parts[0] != "H")
			{
				if (!line.IsEmpty())
					others.Insert(line);

				continue;
			}

			int gridX = parts[1].ToInt();
			int gridZ = parts[2].ToInt();
			int tile = (gridZ / m_iSizeZ) * m_iTilesX + gridX / m_iSizeX;
			array<float> heights = grid.Get(tile);
			if (!heights)
			{
				heights = {};
				if (!api.GetTerrainSurfaceTile(0, tile % m_iTilesX, tile / m_iTilesX, heights))
					continue;

				grid.Insert(tile, heights);
				tiles.Insert(tile);
			}

			int cell = (gridZ % m_iSizeZ) * m_iSizeX + gridX % m_iSizeX;
			if (Math.AbsFloat(heights[cell] - parts[4].ToFloat()) > 0.05)
			{
				kept++;
				continue;
			}

			heights[cell] = parts[3].ToFloat();
			back++;
		}

		file.Close();
		array<ref array<float>> all = {};
		foreach (int wanted : tiles)
		{
			all.Insert(grid.Get(wanted));
		}

		PrintFormat("GZ river bed: %1 heights put back, %2 left alone because they were changed since", back, kept, level: LogLevel.NORMAL);
		return tiles.IsEmpty() || Put(api, tiles, all, "River bed back");
	}
}
#endif
