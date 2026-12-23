[EntityEditorProps(category: "GameScripted/Generators", description: "Potato field generator: places crop prefabs in rows inside a polygon with configurable density and line noise", dynamicBox: true, visible: false)]
class GZ_PotatoFieldGeneratorEntityClass : SCR_AreaGeneratorBaseEntityClass
{
}

//! Place this entity as a child of a PolygonShapeEntity (or closed PolylineShapeEntity) in World Editor.
//! Lays out parallel crop rows across the polygon with optional auto-alignment to the longest edge,
//! natural row waviness + per-plant jitter (m_fLineNoise), and patchy density control (m_fDensity).
class GZ_PotatoFieldGeneratorEntity : SCR_AreaGeneratorBaseEntity
{
	[Attribute(defvalue: "0", desc: "Tick to regenerate the potato field (clears itself)", category: "Potato Field")]
	protected bool m_bRegenerate;

	[Attribute(defvalue: "", uiwidget: UIWidgets.ResourcePickerThumbnail, desc: "Potato plant prefabs to place along the rows", params: "et", category: "Potato Field")]
	protected ref array<ResourceName> m_aPrefabs;

	[Attribute(defvalue: "", uiwidget: UIWidgets.ResourcePickerThumbnail, desc: "Optional earth ridge mound prefabs placed continuously along rows (raises plants onto ridge crests)", params: "et", category: "Potato Field")]
	protected ref array<ResourceName> m_aRidgePrefabs;

	[Attribute(defvalue: "0.9", uiwidget: UIWidgets.Slider, desc: "Plant fill density (0.05 = sparse, 1.0 = every slot filled)", params: "0.05 1.0 0.01", category: "Potato Field")]
	protected float m_fDensity;

	[Attribute(defvalue: "0.75", uiwidget: UIWidgets.Slider, desc: "Distance between planted rows [m]", params: "0.3 3.0 0.05", category: "Potato Field")]
	protected float m_fRowSpacing;

	[Attribute(defvalue: "0.40", uiwidget: UIWidgets.Slider, desc: "Distance between plants along a row [m]", params: "0.15 2.0 0.05", category: "Potato Field")]
	protected float m_fPlantSpacing;

	[Attribute(defvalue: "-1", uiwidget: UIWidgets.Slider, desc: "Row direction [deg]; -1 = auto-align to the longest polygon edge", params: "-1 180 1", category: "Potato Field")]
	protected float m_fRowAngle;

	[Attribute(defvalue: "0.25", uiwidget: UIWidgets.Slider, desc: "Line noise: 0 = rigid straight rows, 1 = organic row wobble and per-plant jitter", params: "0 1 0.01", category: "Potato Field")]
	protected float m_fLineNoise;

	[Attribute(defvalue: "0.80", uiwidget: UIWidgets.Slider, desc: "Minimum random plant scale", params: "0.3 2.0 0.05", category: "Potato Field")]
	protected float m_fScaleMin;

	[Attribute(defvalue: "1.20", uiwidget: UIWidgets.Slider, desc: "Maximum random plant scale", params: "0.3 2.5 0.05", category: "Potato Field")]
	protected float m_fScaleMax;

#ifdef WORKBENCH

	protected static const float GROUND_SINK_M = 0.02;
	protected static const float RIDGE_STEP_M = 1.30;
	protected static const float RIDGE_CREST_HEIGHT_M = 0.18;
	protected static const float MAX_TILT_DEG = 6.0;
	protected static const float MAX_SLOPE_DEG = 32.0;
	protected static const int MAX_ENTITIES_SAFE = 15000;

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeInitInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity)
	{
		super.OnShapeInitInternal(shapeEntitySrc, shapeEntity);
		GenerateField();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeChangedInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, array<vector> mins, array<vector> maxes)
	{
		super.OnShapeChangedInternal(shapeEntitySrc, shapeEntity, mins, maxes);
		GenerateField();
	}

	//------------------------------------------------------------------------------------------------
	protected override void OnShapeTransformInternal(IEntitySource shapeEntitySrc, ShapeEntity shapeEntity, array<vector> mins, array<vector> maxes)
	{
		super.OnShapeTransformInternal(shapeEntitySrc, shapeEntity, mins, maxes);
		GenerateField();
	}

	//------------------------------------------------------------------------------------------------
	protected override bool _WB_OnKeyChanged(BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		if (!super._WB_OnKeyChanged(src, key, ownerContainers, parent))
			return false;

		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || api.UndoOrRedoIsRestoring())
			return true;

		IEntitySource source = api.EntityToSource(this);
		if (key == "m_bRegenerate")
			source.ClearVariable("m_bRegenerate");

		BaseContainerTools.WriteToInstance(this, source);

		if (key == "coords")
			return true;

		if (m_ParentShapeSource)
			GenerateField();
		else
			Print("GZ_PotatoFieldGenerator: place this generator as a child of a polygon/polyline shape first.", LogLevel.WARNING);

		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected void ClearChildren(WorldEditorAPI api, IEntitySource source)
	{
		int childCount = source.GetNumChildren();
		if (childCount <= 0)
			return;

		array<IEntitySource> toDelete = {};
		for (int i = 0; i < childCount; i++)
		{
			IEntitySource child = source.GetChild(i);
			if (child)
				toDelete.Insert(child);
		}

		if (!toDelete.IsEmpty())
			api.DeleteEntities(toDelete);
	}

	//------------------------------------------------------------------------------------------------
	protected float LongestEdgeAngleRad(array<vector> pts)
	{
		float bestLenSq = -1;
		float bestAngle = 0;
		int n = pts.Count();
		for (int i = 0; i < n; i++)
		{
			vector a = pts[i];
			vector b = pts[(i + 1) % n];
			float dx = b[0] - a[0];
			float dz = b[2] - a[2];
			float lenSq = dx * dx + dz * dz;
			if (lenSq > bestLenSq)
			{
				bestLenSq = lenSq;
				bestAngle = Math.Atan2(dz, dx);
			}
		}
		return bestAngle;
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsSlopeAllowed(BaseWorld world, float wx, float wz, float maxSlopeCos)
	{
		float hL = world.GetSurfaceY(wx - 0.25, wz);
		float hR = world.GetSurfaceY(wx + 0.25, wz);
		float hD = world.GetSurfaceY(wx, wz - 0.25);
		float hU = world.GetSurfaceY(wx, wz + 0.25);
		vector normal = Vector(hL - hR, 0.5, hD - hU).Normalized();
		return normal[1] >= maxSlopeCos;
	}

	//------------------------------------------------------------------------------------------------
	protected int PlaceRidgeRow(
		WorldEditorAPI api, IEntitySource source, BaseWorld world, RandomGenerator rng,
		array<float> poly2D, array<ResourceName> validRidges,
		vector uDir, vector vDir, vector uvBounds, vector waveParams,
		float maxSlopeCos, int budgetLeft)
	{
		float ux = uDir[0], uz = uDir[2];
		float vx = vDir[0], vz = vDir[2];
		float uMin = uvBounds[0], uMax = uvBounds[1], v = uvBounds[2];
		float rowFreq = waveParams[0], rowPhase = waveParams[1], waveAmp = waveParams[2];

		int placed = 0;
		float ridgeStart = uMin + 0.45 + rng.RandFloat01() * 0.35;
		for (float ur = ridgeStart; ur <= uMax - 0.35; ur += RIDGE_STEP_M)
		{
			if (placed >= budgetLeft)
				break;

			float vr = v + Math.Sin(ur * rowFreq + rowPhase) * waveAmp;
			float rwx = ur * ux + vr * vx;
			float rwz = ur * uz + vr * vz;
			if (!Math2D.IsPointInPolygon(poly2D, rwx, rwz))
				continue;

			if (!IsSlopeAllowed(world, rwx, rwz, maxSlopeCos))
				continue;

			float rwy = world.GetSurfaceY(rwx, rwz);
			float dvdu = Math.Cos(ur * rowFreq + rowPhase) * rowFreq * waveAmp;
			float tx = ux + dvdu * vx;
			float tz = uz + dvdu * vz;
			float tLen = Math.Sqrt(tx * tx + tz * tz);
			if (tLen > 0.0001)
			{
				tx /= tLen;
				tz /= tLen;
			}

			float ridgeYaw = Math.Atan2(tx, tz) * Math.RAD2DEG;
			float ridgePitch = -Math.Atan2(world.GetSurfaceY(rwx + tx * 0.6, rwz + tz * 0.6) - world.GetSurfaceY(rwx - tx * 0.6, rwz - tz * 0.6), 1.2) * Math.RAD2DEG;
			float ridgeRoll = Math.Atan2(world.GetSurfaceY(rwx + tz * 0.3, rwz - tx * 0.3) - world.GetSurfaceY(rwx - tz * 0.3, rwz + tx * 0.3), 0.6) * Math.RAD2DEG;

			vector rPos = Vector(rwx, rwy + (rng.RandFloat01() - 0.5) * 0.012, rwz);
			ResourceName rPrefab = validRidges[rng.RandInt(0, validRidges.Count())];
			IEntitySource rEnt = api.CreateEntity(rPrefab, string.Empty, m_iSourceLayerID, source, CoordToLocal(rPos), vector.Zero);
			if (!rEnt)
				continue;

			api.SetVariableValue(rEnt, null, "angles", string.Format("%1 %2 %3", ridgePitch, ridgeYaw, ridgeRoll));
			placed++;
		}
		return placed;
	}

	//------------------------------------------------------------------------------------------------
	protected void GenerateField()
	{
		WorldEditorAPI api = _WB_GetEditorAPI();
		if (!api || !m_ParentShapeSource)
			return;

		IEntitySource source = api.EntityToSource(this);
		if (!source)
			return;

		ShapeEntity shape = ShapeEntity.Cast(api.SourceToEntity(m_ParentShapeSource));
		if (!shape)
			return;

		array<vector> localPts = {};
		shape.GenerateTesselatedShape(localPts);
		if (localPts.Count() < 3)
			shape.GetPointsPositions(localPts);
		if (localPts.Count() < 3)
			return;

		array<vector> worldPts = {};
		array<float> poly2D = {};
		foreach (vector lp : localPts)
		{
			vector wp = shape.CoordToParent(lp);
			worldPts.Insert(wp);
			poly2D.Insert(wp[0]);
			poly2D.Insert(wp[2]);
		}

		array<ResourceName> validPrefabs = {};
		if (m_aPrefabs)
		{
			foreach (ResourceName res : m_aPrefabs)
			{
				if (!res.IsEmpty())
					validPrefabs.Insert(res);
			}
		}

		array<ResourceName> validRidges = {};
		if (m_aRidgePrefabs)
		{
			foreach (ResourceName res : m_aRidgePrefabs)
			{
				if (!res.IsEmpty())
					validRidges.Insert(res);
			}
		}

		bool manageAction = !api.IsDoingEditAction();
		if (manageAction)
			api.BeginEntityAction("Generate Potato Field");

		api.BeginEditSequence(source);
		ClearChildren(api, source);

		if (validPrefabs.IsEmpty())
		{
			api.EndEditSequence(source);
			if (manageAction)
				api.EndEntityAction();
			Print("GZ_PotatoFieldGenerator: assign at least one prefab in m_aPrefabs.", LogLevel.WARNING);
			return;
		}

		float rowStep = Math.Max(0.25, m_fRowSpacing);
		float plantStep = Math.Max(0.15, m_fPlantSpacing);
		float density = Math.Clamp(m_fDensity, 0.0, 1.0);
		float noise = Math.Clamp(m_fLineNoise, 0.0, 1.0);
		float scaleLo = Math.Max(0.1, Math.Min(m_fScaleMin, m_fScaleMax));
		float scaleHi = Math.Max(scaleLo, Math.Max(m_fScaleMin, m_fScaleMax));

		// Row direction U (along row) and V (across rows)
		float angleRad;
		if (m_fRowAngle < 0)
			angleRad = LongestEdgeAngleRad(worldPts);
		else
			angleRad = m_fRowAngle * Math.DEG2RAD;

		float ux = Math.Cos(angleRad);
		float uz = Math.Sin(angleRad);
		float vx = -uz;
		float vz = ux;

		// Project polygon onto (U, V) frame
		float uMin = 1e12, uMax = -1e12;
		float vMin = 1e12, vMax = -1e12;
		foreach (vector wp : worldPts)
		{
			float u = wp[0] * ux + wp[2] * uz;
			float v = wp[0] * vx + wp[2] * vz;
			if (u < uMin) uMin = u;
			if (u > uMax) uMax = u;
			if (v < vMin) vMin = v;
			if (v > vMax) vMax = v;
		}

		BaseWorld world = api.GetWorld();
		RandomGenerator rng = new RandomGenerator();
		rng.SetSeed(m_iSeed);

		bool hasRidges = !validRidges.IsEmpty();
		float maxSlopeCos = Math.Cos(MAX_SLOPE_DEG * Math.DEG2RAD);
		float waveAmp = noise * rowStep * 0.22;
		float latJitterMax;
		if (hasRidges)
			latJitterMax = Math.Min(0.09, noise * rowStep * 0.14);
		else
			latJitterMax = noise * rowStep * 0.30;
		float alongJitterMax = noise * plantStep * 0.40;

		int placed = 0;
		int ridgesPlaced = 0;
		int rows = 0;
		float rowPhaseBase = rng.RandFloat01() * Math.PI2;

		for (float v = vMin + rowStep * 0.5; v <= vMax - rowStep * 0.25; v += rowStep)
		{
			rows++;
			float rowPhase = rowPhaseBase + rows * 1.37 + rng.RandFloat01() * 0.8;
			float rowFreq = 0.25 + rng.RandFloat01() * 0.25;
			float startStagger = rng.RandFloat01() * plantStep * noise;

			// Place overlapping earth ridge segments along the row curve when configured
			if (hasRidges)
			{
				ridgesPlaced += PlaceRidgeRow(
					api, source, world, rng, poly2D, validRidges,
					Vector(ux, 0, uz), Vector(vx, 0, vz), Vector(uMin, uMax, v), Vector(rowFreq, rowPhase, waveAmp),
					maxSlopeCos, MAX_ENTITIES_SAFE - placed - ridgesPlaced
				);
			}

			for (float u = uMin + plantStep * 0.5 + startStagger; u <= uMax - plantStep * 0.25; u += plantStep)
			{
				if (placed + ridgesPlaced >= MAX_ENTITIES_SAFE)
					break;

				// Subtle organic patchiness + density check
				float patch = 0.5 + 0.5 * Math.Sin(u * 0.31 + rowPhase) * Math.Cos(v * 0.27 - rowPhaseBase);
				float localDensity = Math.Clamp(density + (patch - 0.5) * 0.18 * noise, 0.0, 1.0);
				if (rng.RandFloat01() > localDensity)
					continue;

				float waveOffset = Math.Sin(u * rowFreq + rowPhase) * waveAmp;
				float jitterV = (rng.RandFloat01() - 0.5) * 2.0 * latJitterMax;
				float jitterU = (rng.RandFloat01() - 0.5) * 2.0 * alongJitterMax;

				float uu = u + jitterU;
				float vv = v + waveOffset + jitterV;

				float wx = uu * ux + vv * vx;
				float wz = uu * uz + vv * vz;

				if (!Math2D.IsPointInPolygon(poly2D, wx, wz))
					continue;

				if (!IsSlopeAllowed(world, wx, wz, maxSlopeCos))
					continue;

				float wy = world.GetSurfaceY(wx, wz);

				float crestLift = 0.0;
				if (hasRidges)
				{
					float latNorm = Math.Clamp(Math.AbsFloat(jitterV) / 0.28, 0.0, 1.0);
					crestLift = RIDGE_CREST_HEIGHT_M * Math.Max(0.45, Math.Cos(latNorm * Math.PI_HALF));
				}

				vector worldPos = Vector(wx, wy + crestLift - GROUND_SINK_M, wz);
				ResourceName prefab = validPrefabs[rng.RandInt(0, validPrefabs.Count())];
				IEntitySource ent = api.CreateEntity(prefab, string.Empty, m_iSourceLayerID, source, CoordToLocal(worldPos), vector.Zero);
				if (!ent)
					continue;

				float yaw = rng.RandFloat01() * 360.0;
				float pitch = (rng.RandFloat01() - 0.5) * 2.0 * MAX_TILT_DEG;
				float roll = (rng.RandFloat01() - 0.5) * 2.0 * MAX_TILT_DEG;
				float scale = Math.Lerp(scaleLo, scaleHi, rng.RandFloat01());

				api.SetVariableValue(ent, null, "angles", string.Format("%1 %2 %3", pitch, yaw, roll));
				api.SetVariableValue(ent, null, "scale", scale.ToString());
				placed++;
			}

			if (placed + ridgesPlaced >= MAX_ENTITIES_SAFE)
				break;
		}

		api.EndEditSequence(source);
		if (manageAction)
			api.EndEntityAction();

		PrintFormat("GZ_PotatoFieldGenerator: placed %1 plants and %2 ridges across %3 rows", placed, ridgesPlaced, rows, level: LogLevel.NORMAL);
	}

#endif // WORKBENCH
}
