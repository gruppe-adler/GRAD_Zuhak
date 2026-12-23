//! Attachable swinging clothesline for GRAD Zuhak (Shashpul).
//! Place the entity origin at Anchor A and drag m_vEndOffset to Anchor B anywhere in 3D space.
//! Generates an exact procedural catenary rope MeshObject (no fixed span length required) and
//! swings the rope + all child GZ_HangingClothComponent props in sync with world wind.

class GZ_ClotheslineRegistry
{
	protected static ref array<GZ_ClotheslineComponent> s_aLines = {};

	static void Register(GZ_ClotheslineComponent line)
	{
		if (line && s_aLines.Find(line) < 0)
			s_aLines.Insert(line);
	}

	static void Unregister(GZ_ClotheslineComponent line)
	{
		s_aLines.RemoveItem(line);
	}

	static void ForgetWorld()
	{
		s_aLines.Clear();
	}
}

//------------------------------------------------------------------------------------------------
[ComponentEditorProps(category: "Shashpul/Clothesline", description: "Procedural catenary clothesline with arbitrary endpoints (origin -> m_vEndOffset) that swings with child clothes in the wind")]
class GZ_ClotheslineComponentClass : ScriptComponentClass
{
}

class GZ_ClotheslineComponent : ScriptComponent
{
	[Attribute("0 0 4.5", UIWidgets.Coords, "End anchor offset in entity-local space (attach anywhere)", params: "inf inf 0 purpose=coords space=entity")]
	protected vector m_vEndOffset;

	[Attribute("0.075", UIWidgets.Slider, "Catenary sag as fraction of span length", "0.01 0.25 0.005")]
	protected float m_fSagRatio;

	[Attribute("0.006", UIWidgets.Slider, "Rope radius in meters", "0.002 0.02 0.001")]
	protected float m_fRopeRadius;

	[Attribute("16", UIWidgets.Slider, "Number of segments along the rope", "6 32 1")]
	protected int m_iRopeSegments;

	[Attribute("{A7C4E9120B3851D2}Assets/Props/Bamiyan/Data/Bamiyan_Clothesline_Rope.emat", UIWidgets.ResourceNamePicker, "Rope material", "emat")]
	protected ResourceName m_sRopeMaterial;

	[Attribute("1.0", UIWidgets.Slider, "Wind sway multiplier", "0 3 0.05")]
	protected float m_fWindScale;

	[Attribute("1", UIWidgets.CheckBox, "Snap child hanging clothes onto the catenary curve automatically")]
	protected bool m_bSnapChildrenToRope;

	[Attribute("40", UIWidgets.Slider, "Full-rate animation distance (m)", "10 150 5")]
	protected float m_fFullLodDist;

	[Attribute("90", UIWidgets.Slider, "Max animation distance before freezing (m)", "20 250 5")]
	protected float m_fFreezeDist;

	// Procedural rope resource kept alive for owner.SetObject()
	protected ref Resource m_RopeMeshRes;
	protected ref array<GZ_HangingClothComponent> m_aClothes = {};

	// Chord geometry in owner-local space
	protected vector m_vChordRight;
	protected vector m_vChordUp;
	protected vector m_vChordFwd;
	protected float m_fSpanLength;
	protected float m_fSagMax;

	// Captured rest world transform (so rolling around WorldChordFwd keeps Anchor A & Anchor B 100% fixed!)
	protected bool m_bRuntimeInit;
	protected vector m_vRestMat[4];
	protected vector m_vWorldChordRight;
	protected vector m_vWorldChordFwd;

	// Swing solver state
	protected float m_fRopeRoll;
	protected float m_fRopeVel;
	protected float m_fPhaseOffset;
	protected float m_fAccumDt;
	protected float m_fTime;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);

		ComputeChordBasis(owner);
		BuildRopeMeshOnEntity(owner);

		if (!GetGame() || !GetGame().InPlayMode())
		{
			if (m_bSnapChildrenToRope)
				SnapChildrenToRope(owner, false);
			return;
		}

		// Dedicated server does not need visual wind animation
		if (System.IsConsoleApp())
			return;

		vector pos = owner.GetOrigin();
		m_fPhaseOffset = Math.Mod(Math.AbsFloat(pos[0] * 0.93 + pos[2] * 1.37), Math.PI2);

		GZ_ClotheslineRegistry.Register(this);
		owner.SetFlags(EntityFlags.ACTIVE, false);
		SetEventMask(owner, EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		GZ_ClotheslineRegistry.Unregister(this);
		m_aClothes.Clear();
		m_RopeMeshRes = null;
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected void ComputeChordBasis(IEntity owner)
	{
		m_fSpanLength = m_vEndOffset.Length();
		if (m_fSpanLength < 0.25)
		{
			m_vEndOffset = Vector(0, 0, 1.0);
			m_fSpanLength = 1.0;
		}

		m_fSagMax = m_fSpanLength * Math.Clamp(m_fSagRatio, 0.005, 0.35);
		m_vChordFwd = m_vEndOffset / m_fSpanLength;

		// Align sag plane with world gravity even if the parent entity is pitched/rolled
		vector localUp = owner.VectorToLocal(Vector(0, 1, 0));
		if (localUp.LengthSq() < 0.001)
			localUp = Vector(0, 1, 0);
		else
			localUp.Normalize();

		m_vChordRight = localUp * m_vChordFwd;
		if (m_vChordRight.LengthSq() < 0.0001)
			m_vChordRight = Vector(1, 0, 0) * m_vChordFwd;
		m_vChordRight.Normalize();

		m_vChordUp = m_vChordFwd * m_vChordRight;
		m_vChordUp.Normalize();
	}

	//------------------------------------------------------------------------------------------------
	protected float EvalSag(float u)
	{
		return 4.0 * m_fSagMax * u * (1.0 - u);
	}

	//------------------------------------------------------------------------------------------------
	//! Builds a procedural 6-sided catenary tube MeshObject directly on targetEnt in owner-local space.
	protected void BuildRopeMeshOnEntity(IEntity targetEnt)
	{
		if (!targetEnt || m_fSpanLength < 0.25)
			return;

		int segs = Math.Clamp(m_iRopeSegments, 6, 32);
		const int SIDES = 6;
		int rings = segs + 1;
		int vertCount = rings * (SIDES + 1);
		int triCount = segs * SIDES * 2;
		int idxCount = triCount * 3;

		vector verts[256]; // up to 33 * 7 = 231 verts
		float uvs[512];
		int indices[1200]; // up to 32 * 6 * 6 = 1152 indices

		float rad = Math.Clamp(m_fRopeRadius, 0.002, 0.03);
		int vIdx = 0;
		int uvIdx = 0;

		for (int i = 0; i < rings; i++)
		{
			float u = i / (float)segs;
			float z = u * m_fSpanLength;
			float y = -EvalSag(u);
			vector tang = Vector(0, -4.0 * m_fSagMax * (1.0 - 2.0 * u), m_fSpanLength);
			tang.Normalize();
			vector rgt = Vector(1, 0, 0);
			vector up = tang * rgt;
			up.Normalize();

			vector centerChord = Vector(0, y, z);

			for (int s = 0; s <= SIDES; s++)
			{
				float ang = (s / (float)SIDES) * Math.PI2;
				vector offsetChord = rgt * (Math.Cos(ang) * rad) + up * (Math.Sin(ang) * rad);
				vector ptChord = centerChord + offsetChord;
				verts[vIdx] = m_vChordRight * ptChord[0] + m_vChordUp * ptChord[1] + m_vChordFwd * ptChord[2];

				uvs[uvIdx] = (s / (float)SIDES);
				uvs[uvIdx + 1] = u * m_fSpanLength * 4.0;
				vIdx++;
				uvIdx += 2;
			}
		}

		int ii = 0;
		int stride = SIDES + 1;
		for (int i = 0; i < segs; i++)
		{
			int row0 = i * stride;
			int row1 = (i + 1) * stride;
			for (int s = 0; s < SIDES; s++)
			{
				int a = row0 + s;
				int b = row0 + s + 1;
				int c = row1 + s;
				int d = row1 + s + 1;
				indices[ii++] = a;
				indices[ii++] = c;
				indices[ii++] = b;
				indices[ii++] = b;
				indices[ii++] = c;
				indices[ii++] = d;
			}
		}

		int numVerts[1] = { vertCount };
		int numIndices[1] = { idxCount };
		string mats[1] = { m_sRopeMaterial };

		m_RopeMeshRes = MeshObject.Create(1, numVerts, numIndices, mats, MeshObjectFlags.UPDATE_BOUNDBOX);
		if (!m_RopeMeshRes || !m_RopeMeshRes.IsValid())
			return;

		MeshObject mesh = m_RopeMeshRes.GetResource().ToMeshObject();
		if (!mesh)
			return;

		mesh.UpdateVerts(0, verts, uvs);
		mesh.UpdateIndices(0, indices);
		targetEnt.SetObject(mesh, "");
		targetEnt.SetFlags(EntityFlags.VISIBLE, false);
	}

	//------------------------------------------------------------------------------------------------
	protected void CollectClothes(IEntity parent, out array<GZ_HangingClothComponent> outList)
	{
		outList = {};
		IEntity child = parent.GetChildren();
		while (child)
		{
			GZ_HangingClothComponent cloth = GZ_HangingClothComponent.Cast(child.FindComponent(GZ_HangingClothComponent));
			if (cloth)
				outList.Insert(cloth);
			child = child.GetSibling();
		}
	}

	//------------------------------------------------------------------------------------------------
	protected float ResolveClothU(GZ_HangingClothComponent cloth, int index, int total)
	{
		if (cloth.m_fRopeU >= 0.0)
			return Math.Clamp(cloth.m_fRopeU, 0.05, 0.95);

		if (total <= 1)
			return 0.5;

		return 0.16 + (0.68 * index) / (total - 1);
	}

	//------------------------------------------------------------------------------------------------
	protected void SnapChildrenToRope(IEntity owner, bool storeRuntime)
	{
		array<GZ_HangingClothComponent> list;
		CollectClothes(owner, list);
		if (storeRuntime)
			m_aClothes.Clear();

		int n = list.Count();
		for (int i = 0; i < n; i++)
		{
			GZ_HangingClothComponent cloth = list[i];
			IEntity clothEnt = cloth.GetOwner();
			if (!clothEnt)
				continue;

			float u = ResolveClothU(cloth, i, n);
			vector ptChord = Vector(0, -EvalSag(u), u * m_fSpanLength);
			vector ptLocal = m_vChordRight * ptChord[0] + m_vChordUp * ptChord[1] + m_vChordFwd * ptChord[2];

			vector mat[4];
			mat[0] = m_vChordRight;
			mat[1] = m_vChordUp;
			mat[2] = m_vChordFwd;
			mat[3] = ptLocal;
			clothEnt.SetLocalTransform(mat);

			if (storeRuntime)
			{
				cloth.SetRopeAnchor(ptLocal, m_vChordRight, m_vChordUp, m_vChordFwd);
				m_aClothes.Insert(cloth);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Rodrigues rotation of vector v around unit axis k by angle rad
	protected vector RotateAroundAxis(vector v, vector k, float cosA, float sinA)
	{
		return v * cosA + (k * v) * sinA + k * (vector.Dot(k, v) * (1.0 - cosA));
	}

	//------------------------------------------------------------------------------------------------
	protected void InitRuntime(IEntity owner)
	{
		m_bRuntimeInit = true;
		ComputeChordBasis(owner);
		BuildRopeMeshOnEntity(owner);

		owner.GetWorldTransform(m_vRestMat);
		m_vWorldChordFwd = owner.VectorToParent(m_vChordFwd);
		m_vWorldChordFwd.Normalize();
		m_vWorldChordRight = owner.VectorToParent(m_vChordRight);
		m_vWorldChordRight.Normalize();

		SnapChildrenToRope(owner, true);
		Print(string.Format("[GZ_Clothesline] Runtime active: span=%1m, clothes=%2", m_fSpanLength, m_aClothes.Count()), LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		if (timeSlice <= 0)
			return;

		if (!m_bRuntimeInit)
		{
			InitRuntime(owner);
			return;
		}

		BaseWorld world = owner.GetWorld();
		if (!world)
			return;

		// Distance-based LOD throttling relative to active camera
		vector camMat[4];
		world.GetCurrentCamera(camMat);
		vector midWorld = m_vRestMat[3] + m_vWorldChordFwd * (m_fSpanLength * 0.5);
		float distSq = vector.DistanceSq(camMat[3], midWorld);

		float freezeSq = m_fFreezeDist * m_fFreezeDist;
		if (distSq > freezeSq)
			return;

		float fullSq = m_fFullLodDist * m_fFullLodDist;
		m_fAccumDt += timeSlice;
		if (distSq > fullSq && m_fAccumDt < 0.066)
			return;

		float dt = Math.Min(m_fAccumDt, 0.05);
		m_fAccumDt = 0;
		m_fTime += dt;

		// Read synced world wind from TimeAndWeatherManagerEntity
		float windSpeed = 2.5;
		float windDirDeg = 45.0;
		ChimeraWorld chWorld = ChimeraWorld.CastFrom(world);
		if (chWorld)
		{
			TimeAndWeatherManagerEntity weather = chWorld.GetTimeAndWeatherManager();
			if (weather)
			{
				windSpeed = weather.GetWindSpeed();
				windDirDeg = weather.GetWindDirection();
			}
		}

		// World wind vector + subtle ambient breeze so even calm weather has gentle life
		float rad = windDirDeg * Math.DEG2RAD;
		float effSpeed = Math.Max(windSpeed, 2.0);
		vector windVecWorld = Vector(Math.Sin(rad), 0, Math.Cos(rad)) * effSpeed;
		float crossWind = vector.Dot(windVecWorld, m_vWorldChordRight);

		// Add turbulent cross-eddy so the line still sways even when wind blows parallel to the rope
		float eddy = effSpeed * 0.45 * Math.Sin(m_fTime * 1.35 + m_fPhaseOffset);
		float gustWave = 1.0 + 0.45 * Math.Sin(m_fTime * 1.15 + m_fPhaseOffset)
			+ 0.25 * Math.Sin(m_fTime * 2.35 + m_fPhaseOffset * 1.6);
		float effWind = (crossWind * gustWave + eddy) * m_fWindScale;

		// Rope catenary pendulum roll around chord axis A->B (subtle & realistic: 4-16 deg, keeps both ends 100% locked!)
		float targetRopeRoll = Math.Clamp(effWind * 0.022, -0.26, 0.26);
		float ropeAccel = (targetRopeRoll - m_fRopeRoll) * 6.5 - m_fRopeVel * 2.2;
		m_fRopeVel += ropeAccel * dt;
		m_fRopeRoll = Math.Clamp(m_fRopeRoll + m_fRopeVel * dt, -0.32, 0.32);

		float cr = Math.Cos(m_fRopeRoll);
		float sr = Math.Sin(m_fRopeRoll);
		vector rolledMat[4];
		rolledMat[0] = RotateAroundAxis(m_vRestMat[0], m_vWorldChordFwd, cr, sr);
		rolledMat[1] = RotateAroundAxis(m_vRestMat[1], m_vWorldChordFwd, cr, sr);
		rolledMat[2] = RotateAroundAxis(m_vRestMat[2], m_vWorldChordFwd, cr, sr);
		rolledMat[3] = m_vRestMat[3];
		owner.SetWorldTransform(rolledMat);
		owner.Update();

		// Secondary cloth wave drive (passed to each garment's 6-bone smooth bending solver)
		float targetSecondary = Math.Clamp(effWind * 0.075, -0.70, 0.70);
		float gustPhase = m_fTime * (1.2 + Math.Min(windSpeed * 0.12, 1.8));
		foreach (GZ_HangingClothComponent cloth : m_aClothes)
		{
			if (cloth && !cloth.IsDetached())
				cloth.StepSwing(dt, targetSecondary, gustPhase);
		}
	}

	//------------------------------------------------------------------------------------------------
#ifdef WORKBENCH
	override bool _WB_OnKeyChanged(IEntity owner, BaseContainer src, string key, BaseContainerList ownerContainers, IEntity parent)
	{
		if (key == "m_vEndOffset" || key == "m_fSagRatio" || key == "m_fRopeRadius" || key == "m_iRopeSegments" || key == "m_sRopeMaterial" || key == "m_bSnapChildrenToRope")
		{
			ComputeChordBasis(owner);
			BuildRopeMeshOnEntity(owner);
			if (m_bSnapChildrenToRope)
				SnapChildrenToRope(owner, false);
		}
		return super._WB_OnKeyChanged(owner, src, key, ownerContainers, parent);
	}
#endif
}
