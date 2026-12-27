//! Outlines of the stones that stand in rivers, cut at ten heights. Measured from the built models (2026-12-27), because the
//! foam has to fit the part that sticks out of the water, and the tip of a stone is far narrower than its bounding box says.
//! A stone model that is not listed is taken as an egg
class GZ_StoneOutline
{
	protected static const int ROWS = 10;		//!< at 5, 15 .. 95 % of the height
	protected static const int COLUMNS = 6;	//!< middle x and z from the middle of the bounds, half widths along x, x+z, z, z-x; all as a share of the longest side
	protected static ref map<string, ref array<float>> s_mOutlines;

	//------------------------------------------------------------------------------------------------
	//! \param[in] height where the stone is cut, 0 = foot, 1 = top
	//! \param[in] yaw direction of the current as seen from the unturned stone [degrees]
	//! \param[out] middle of the cut from the middle of the bounds, share of the longest side (x, 0, z)
	//! \param[out] across half width across the current, share of the longest side
	//! \param[out] along half length along the current, share of the longest side
	static bool Cut(string prefab, float height, float yaw, out vector middle, out float across, out float along)
	{
		if (!s_mOutlines)
			Fill();

		array<float> outline;
		foreach (string name, array<float> candidate : s_mOutlines)
		{
			if (prefab.Contains(name))
			{
				outline = candidate;
				break;
			}
		}

		if (!outline || height >= 1)
			return false;

		float at = Math.Clamp(height * ROWS - 0.5, 0, ROWS - 1);
		int row = Math.Min(Math.Floor(at), ROWS - 2);
		float share = at - row;
		array<float> cut = {};
		for (int i = 0; i < COLUMNS; i++)
		{
			cut.Insert(Math.Lerp(outline[row * COLUMNS + i], outline[(row + 1) * COLUMNS + i], share));
		}

		// the last slice is at 95 %, from there it closes to the tip
		float tip = 1;
		if (height > 0.95)
			tip = (1 - height) / 0.05;

		middle = Vector(cut[0], 0, cut[1]);
		across = tip * HalfWidth(cut, -yaw);
		along = tip * HalfWidth(cut, 90 - yaw);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	//! Half width in any direction from the four measured ones
	//! \param[in] angle from x towards z [degrees]
	protected static float HalfWidth(notnull array<float> cut, float angle)
	{
		float radians = 2 * angle * Math.DEG2RAD;
		float mean = 0.25 * (cut[2] + cut[3] + cut[4] + cut[5]);
		float result = mean + 0.5 * (cut[2] - cut[4]) * Math.Cos(radians) + 0.5 * (cut[3] - cut[5]) * Math.Sin(radians);
		return result + 0.25 * (cut[2] + cut[4] - cut[3] - cut[5]) * Math.Cos(2 * radians);
	}

	//------------------------------------------------------------------------------------------------
	protected static void Fill()
	{
		s_mOutlines = new map<string, ref array<float>>();
		s_mOutlines.Insert("Rock_Debris_DesertMonolith_A", {
			0, 0, 0.49, 0.47, 0.38, 0.42,
			-0.03, 0, 0.47, 0.47, 0.37, 0.4,
			-0.06, 0, 0.44, 0.45, 0.35, 0.36,
			-0.07, -0.01, 0.41, 0.41, 0.32, 0.33,
			-0.05, -0.02, 0.35, 0.37, 0.29, 0.3,
			-0.02, -0.02, 0.29, 0.32, 0.26, 0.26,
			-0.03, -0.02, 0.27, 0.29, 0.23, 0.21,
			-0.04, -0.02, 0.24, 0.26, 0.19, 0.17,
			0, -0.03, 0.16, 0.18, 0.15, 0.1,
			0.04, -0.04, 0.09, 0.12, 0.09, 0.04
		});
		s_mOutlines.Insert("Rock_Debris_DesertMonolith_B", {
			0.01, -0.02, 0.39, 0.38, 0.46, 0.41,
			0.01, 0, 0.43, 0.43, 0.49, 0.44,
			-0.02, 0.01, 0.42, 0.44, 0.48, 0.43,
			-0.03, 0.02, 0.39, 0.41, 0.46, 0.42,
			-0.05, 0.02, 0.36, 0.37, 0.42, 0.4,
			-0.07, 0.04, 0.32, 0.34, 0.38, 0.35,
			-0.05, 0.06, 0.26, 0.32, 0.34, 0.31,
			-0.05, 0.1, 0.23, 0.27, 0.3, 0.28,
			-0.05, 0.11, 0.21, 0.22, 0.23, 0.23,
			0, 0.05, 0.13, 0.12, 0.08, 0.09
		});
		s_mOutlines.Insert("Rock_Debris_DesertMonolith_C", {
			0.02, -0.01, 0.48, 0.42, 0.38, 0.41,
			0, 0.01, 0.5, 0.41, 0.38, 0.41,
			0, 0.02, 0.49, 0.41, 0.36, 0.4,
			0.01, 0, 0.46, 0.4, 0.34, 0.39,
			0.02, 0, 0.44, 0.38, 0.33, 0.38,
			0.05, 0.01, 0.37, 0.36, 0.3, 0.33,
			0.07, 0.01, 0.27, 0.26, 0.25, 0.25,
			0.03, 0.08, 0.2, 0.19, 0.18, 0.18,
			0.06, 0.1, 0.12, 0.14, 0.15, 0.13,
			0.07, 0.14, 0.05, 0.05, 0.07, 0.06
		});
		s_mOutlines.Insert("Rock_Debris_DesertMonolith_D", {
			0, -0.01, 0.47, 0.49, 0.49, 0.51,
			0.01, -0.03, 0.43, 0.48, 0.46, 0.49,
			0.02, -0.03, 0.4, 0.46, 0.43, 0.45,
			0.03, -0.04, 0.37, 0.44, 0.4, 0.42,
			0.05, -0.04, 0.31, 0.4, 0.36, 0.39,
			0.08, -0.02, 0.29, 0.35, 0.32, 0.33,
			0.11, -0.02, 0.26, 0.3, 0.28, 0.29,
			0.1, -0.03, 0.22, 0.25, 0.24, 0.24,
			0.08, 0.02, 0.17, 0.18, 0.17, 0.19,
			0.08, 0.02, 0.13, 0.14, 0.11, 0.14
		});
		s_mOutlines.Insert("Rock_Debris_DesertSlab", {
			0.01, -0.01, 0.47, 0.43, 0.41, 0.53,
			0.01, -0.01, 0.49, 0.47, 0.44, 0.59,
			0, 0, 0.49, 0.5, 0.46, 0.62,
			0, 0, 0.49, 0.52, 0.47, 0.62,
			0, 0, 0.5, 0.53, 0.47, 0.61,
			0, -0.01, 0.5, 0.53, 0.47, 0.59,
			-0.01, -0.01, 0.49, 0.52, 0.46, 0.57,
			-0.01, 0, 0.48, 0.46, 0.44, 0.54,
			-0.02, 0.01, 0.43, 0.41, 0.41, 0.5,
			-0.03, 0.01, 0.39, 0.31, 0.36, 0.45
		});
		s_mOutlines.Insert("Rock_Debris_DesertStone", {
			0.01, -0.02, 0.47, 0.37, 0.37, 0.38,
			0.02, -0.01, 0.48, 0.39, 0.4, 0.38,
			0.02, 0, 0.48, 0.39, 0.41, 0.39,
			0.02, 0, 0.48, 0.38, 0.43, 0.39,
			0, 0, 0.5, 0.38, 0.43, 0.4,
			0, 0, 0.49, 0.37, 0.43, 0.4,
			-0.01, -0.01, 0.49, 0.36, 0.4, 0.39,
			0, -0.01, 0.48, 0.37, 0.39, 0.38,
			0, 0.02, 0.38, 0.36, 0.33, 0.37,
			0.05, 0.07, 0.28, 0.31, 0.26, 0.28
		});
		s_mOutlines.Insert("Rock_Debris_WeatheredSandstoneBoulder", {
			-0.01, 0.01, 0.44, 0.36, 0.42, 0.4,
			-0.01, 0, 0.47, 0.35, 0.4, 0.41,
			-0.01, 0, 0.49, 0.35, 0.42, 0.43,
			0, 0, 0.5, 0.35, 0.43, 0.44,
			0.01, 0.01, 0.49, 0.35, 0.42, 0.44,
			0.02, 0.01, 0.47, 0.34, 0.39, 0.43,
			0.01, 0.03, 0.45, 0.34, 0.35, 0.41,
			-0.02, 0.02, 0.39, 0.32, 0.33, 0.36,
			0.01, 0.02, 0.34, 0.28, 0.29, 0.31,
			0.09, 0.06, 0.23, 0.14, 0.22, 0.24
		});
		s_mOutlines.Insert("Rock_Debris_WeatheredStoneChunk", {
			0, -0.02, 0.42, 0.33, 0.4, 0.39,
			-0.01, -0.01, 0.44, 0.34, 0.44, 0.39,
			-0.01, 0, 0.46, 0.34, 0.45, 0.38,
			0, 0, 0.49, 0.35, 0.45, 0.39,
			0, 0, 0.5, 0.35, 0.45, 0.38,
			0.02, 0.02, 0.48, 0.36, 0.42, 0.38,
			0.03, 0.02, 0.46, 0.37, 0.41, 0.38,
			0, 0.02, 0.42, 0.36, 0.4, 0.35,
			-0.09, 0.05, 0.31, 0.31, 0.33, 0.28,
			-0.14, 0.14, 0.18, 0.22, 0.19, 0.1
		});
		s_mOutlines.Insert("GraniteBeachStone_01", {
			-0.18, -0.06, 0.2, 0.22, 0.19, 0.16,
			-0.11, -0.01, 0.31, 0.34, 0.3, 0.26,
			-0.07, -0.02, 0.41, 0.46, 0.38, 0.34,
			-0.02, -0.01, 0.47, 0.51, 0.42, 0.37,
			0, 0, 0.49, 0.51, 0.43, 0.39,
			0.01, 0, 0.48, 0.49, 0.41, 0.39,
			0.01, 0.02, 0.47, 0.45, 0.39, 0.38,
			0.04, 0.04, 0.43, 0.41, 0.34, 0.34,
			0.11, 0.08, 0.32, 0.28, 0.25, 0.27,
			0.15, 0.11, 0.19, 0.16, 0.13, 0.16
		});
		s_mOutlines.Insert("GraniteBeachStone_02", {
			0.07, 0.13, 0.15, 0.16, 0.1, 0.09,
			0.05, -0.03, 0.36, 0.35, 0.39, 0.39,
			0, -0.01, 0.46, 0.38, 0.43, 0.48,
			0, 0, 0.49, 0.39, 0.43, 0.5,
			0, 0, 0.5, 0.39, 0.44, 0.51,
			0, 0.01, 0.49, 0.39, 0.43, 0.5,
			-0.01, 0.02, 0.49, 0.39, 0.41, 0.48,
			-0.01, 0.04, 0.47, 0.38, 0.36, 0.45,
			-0.01, 0.06, 0.43, 0.35, 0.31, 0.4,
			0, 0.07, 0.34, 0.26, 0.19, 0.3
		});
		s_mOutlines.Insert("GraniteBeachStone_03", {
			0.05, 0, 0.16, 0.16, 0.22, 0.19,
			0.02, -0.03, 0.24, 0.26, 0.36, 0.32,
			-0.01, -0.02, 0.29, 0.31, 0.45, 0.39,
			0, 0, 0.32, 0.33, 0.48, 0.44,
			0, 0, 0.33, 0.33, 0.5, 0.48,
			0, 0, 0.33, 0.32, 0.5, 0.49,
			0.01, -0.01, 0.32, 0.3, 0.48, 0.48,
			0.02, -0.05, 0.29, 0.27, 0.43, 0.44,
			0.03, -0.2, 0.24, 0.19, 0.25, 0.28,
			0.11, -0.23, 0.09, 0.11, 0.14, 0.13
		});
	}
}
