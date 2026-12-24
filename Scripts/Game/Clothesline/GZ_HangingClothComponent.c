//! Hanging cloth prop attached to a GZ_ClotheslineComponent.
//! Handles secondary spring-damper wind swing, bullet-hit angular kick, and shot-off detachment + fallen debris.

[ComponentEditorProps(category: "Shashpul/Clothesline", description: "Hanging cloth prop on a clothesline: secondary wind swing + shot-off debris")]
class GZ_HangingClothComponentClass : ScriptComponentClass
{
}

class GZ_HangingClothComponent : ScriptComponent
{
	[Attribute("-1", UIWidgets.Slider, "Normalized position along rope (0.08..0.92), or -1 to auto-space", "-1 1 0.01")]
	float m_fRopeU;

	[Attribute("1.0", UIWidgets.Slider, "Wind flexibility (0.4 = heavy wool, 1.0 = linen, 1.6 = light scarf)", "0.2 2.5 0.05")]
	float m_fWindWeight;

	[Attribute("4.5", UIWidgets.Slider, "Pendulum spring stiffness", "0.5 16 0.1")]
	float m_fStiffness;

	[Attribute("1.8", UIWidgets.Slider, "Pendulum damping", "0.2 8 0.1")]
	float m_fDamping;

	[Attribute("", UIWidgets.ResourceNamePicker, "Fallen crumpled cloth prefab spawned when shot off", "et")]
	ResourceName m_sFallenPrefab;

	[Attribute("", UIWidgets.ResourceNamePicker, "Torn AlphaTest material swapped on first hit (see-through bullet holes)", "emat")]
	ResourceName m_sTornMaterial;

	[Attribute("", UIWidgets.ResourceNamePicker, "Torn AlphaTest back-side material swapped on first hit", "emat")]
	ResourceName m_sTornBackMaterial;

	[Attribute("", UIWidgets.ResourceNamePicker, "Cloth material remapped onto the fallen debris pile", "emat")]
	ResourceName m_sFallenMaterial;

	[Attribute("0.65", UIWidgets.Slider, "Health fraction below which the garment visibly rips/tears", "0.05 0.95 0.05")]
	float m_fTearHealthRatio;

	// Runtime state (client-side visual simulation)
	protected float m_fLocalRoll;
	protected float m_fAngVel;
	protected float m_fPhaseOffset;
	protected bool m_bDetached;
	protected bool m_bTorn;
	protected int m_iFallState; // 0 = hanging, 1 = falling, 2 = settling on ground, 3 = landed
	protected float m_fFallTime;
	protected float m_fSettleTime;
	protected vector m_vFallPos;
	protected vector m_vFallVel;
	protected vector m_vFallAngles;
	protected vector m_vFallAngVel;
	protected vector m_vLandStartMat[4];
	protected vector m_vLandTargetMat[4];
	protected float m_fFoldSign;
	protected vector m_vBaseRight;
	protected vector m_vBaseUp;
	protected vector m_vBaseFwd;
	protected vector m_vBaseLocalPos;

	// Skinned bone chain for smooth cloth vertex bending (optional; falls back to subtle rigid sway if unrigged)
	protected bool m_bBonesChecked;
	protected bool m_bHasBones;
	protected TNodeId m_BoneTorso1 = -1;
	protected TNodeId m_BoneTorso2 = -1;
	protected TNodeId m_BoneTorso3 = -1;
	protected TNodeId m_BoneSleeveL = -1;
	protected TNodeId m_BoneSleeveR = -1;

	//------------------------------------------------------------------------------------------------
	override void OnPostInit(IEntity owner)
	{
		super.OnPostInit(owner);
		vector pos = owner.GetOrigin();
		m_fPhaseOffset = Math.Mod(Math.AbsFloat(pos[0] * 1.73 + pos[2] * 2.41 + pos[1] * 0.91), Math.PI2);
		m_vBaseRight = Vector(1, 0, 0);
		m_vBaseUp = Vector(0, 1, 0);
		m_vBaseFwd = Vector(0, 0, 1);
	}

	//------------------------------------------------------------------------------------------------
	void SetRopeAnchor(vector localPos, vector chordRight, vector chordUp, vector chordFwd)
	{
		m_vBaseLocalPos = localPos;
		m_vBaseRight = chordRight;
		m_vBaseUp = chordUp;
		m_vBaseFwd = chordFwd;
	}

	//------------------------------------------------------------------------------------------------
	bool IsDetached()
	{
		return m_bDetached;
	}

	//------------------------------------------------------------------------------------------------
	bool IsTorn()
	{
		return m_bTorn;
	}

	//------------------------------------------------------------------------------------------------
	protected void RemapClothMaterial(IEntity target, ResourceName frontMat, ResourceName backMat = "")
	{
		if (!target || System.IsConsoleApp())
			return;

		VObject mesh = target.GetVObject();
		if (!mesh)
			return;

		string materials[64];
		int count = mesh.GetMaterials(materials);
		string remap;
		for (int i = 0; i < count; i++)
		{
			string lower = materials[i];
			lower.ToLower();
			if (lower.Contains("_back") && !backMat.IsEmpty())
				remap += string.Format("$remap '%1' '%2';", materials[i], backMat);
			else if (!frontMat.IsEmpty() && (lower.Contains("cloth") || lower.Contains("rug") || lower.Contains("dress") || lower.Contains("shawl") || lower.Contains("dupatta")))
				remap += string.Format("$remap '%1' '%2';", materials[i], frontMat);
		}

		if (!remap.IsEmpty())
			target.SetObject(mesh, remap);
	}

	//------------------------------------------------------------------------------------------------
	//! Swap hanging garment to its AlphaTest ripped/perforated front + back materials on first hit
	void ApplyTornState()
	{
		if (m_bTorn || m_bDetached)
			return;

		m_bTorn = true;
		IEntity owner = GetOwner();
		RemapClothMaterial(owner, m_sTornMaterial, m_sTornBackMaterial);
		// SetObject(mesh, remap) recreates the visual mesh instance -> re-bind skeleton bone handles!
		if (owner)
			CacheClothBones(owner);
	}

	//------------------------------------------------------------------------------------------------
	//! Kick the hanging garment when grazed or hit by a bullet/blast
	void ApplyHitImpulse(float impulseRadPerSec)
	{
		if (m_bDetached)
			return;

		m_fAngVel = Math.Clamp(m_fAngVel + impulseRadPerSec, -8.0, 8.0);
	}

	//------------------------------------------------------------------------------------------------
	protected void CacheClothBones(IEntity owner)
	{
		m_bBonesChecked = true;
		Animation anim = owner.GetAnimation();
		if (!anim)
			return;

		m_BoneTorso1 = anim.GetBoneIndex("torso_1");
		m_BoneTorso2 = anim.GetBoneIndex("torso_2");
		m_BoneTorso3 = anim.GetBoneIndex("torso_3");
		m_BoneSleeveL = anim.GetBoneIndex("sleeve_L");
		m_BoneSleeveR = anim.GetBoneIndex("sleeve_R");

		m_bHasBones = (m_BoneTorso1 != -1 || m_BoneTorso2 != -1 || m_BoneTorso3 != -1);
		if (m_bHasBones)
		{
			Print(string.Format("[GZ_HangingCloth] Skinned bones bound: t1=%1 t2=%2 t3=%3 sL=%4 sR=%5",
				m_BoneTorso1, m_BoneTorso2, m_BoneTorso3, m_BoneSleeveL, m_BoneSleeveR), LogLevel.NORMAL);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Advance secondary cloth bend + traveling wave through the 6-bone skinning chain
	void StepSwing(float dt, float targetSecondaryRoll, float gustPhase)
	{
		if (m_bDetached)
			return;

		IEntity owner = GetOwner();
		if (!owner)
			return;

		if (!m_bBonesChecked)
			CacheClothBones(owner);

		// Add per-garment organic gust flutter so neighbouring clothes never move in lockstep
		float gust = Math.Sin(gustPhase * 1.35 + m_fPhaseOffset) * 0.14
			+ Math.Sin(gustPhase * 2.65 + m_fPhaseOffset * 1.7) * 0.07;
		float desired = Math.Clamp((targetSecondaryRoll + gust) * m_fWindWeight, -0.75, 0.75);

		float accel = (desired - m_fLocalRoll) * m_fStiffness - m_fAngVel * m_fDamping;
		m_fAngVel += accel * dt;
		m_fLocalRoll = Math.Clamp(m_fLocalRoll + m_fAngVel * dt, -0.85, 0.85);

		if (m_bHasBones)
		{
			// Keep the top pin pivot subtle (~15% of wind angle) so clothespins stay vertical on the rope
			float pinRoll = m_fLocalRoll * 0.18;
			float c = Math.Cos(pinRoll);
			float s = Math.Sin(pinRoll);
			vector mat[4];
			mat[0] = m_vBaseRight * c + m_vBaseUp * s;
			mat[1] = m_vBaseUp * c - m_vBaseRight * s;
			mat[2] = m_vBaseFwd;
			mat[3] = m_vBaseLocalPos;
			owner.SetLocalTransform(mat);

			// Traveling cloth wave down torso_1 -> torso_2 -> torso_3 (SetBone angles are in RADIANS!)
			// Keep each bone's bend gentle (0.08 - 0.28 rad = ~5 - 16 deg) so the chain forms a smooth fabric curve
			float baseRad = m_fLocalRoll * 0.45;
			float wave1 = Math.Sin(gustPhase * 1.9 + m_fPhaseOffset) * 0.055 * m_fWindWeight;
			float wave2 = Math.Sin(gustPhase * 1.9 + m_fPhaseOffset - 0.85) * 0.095 * m_fWindWeight;
			float wave3 = Math.Sin(gustPhase * 1.9 + m_fPhaseOffset - 1.70) * 0.140 * m_fWindWeight;
			float twist2 = Math.Sin(gustPhase * 1.55 + m_fPhaseOffset + 0.5) * 0.040 * m_fWindWeight;
			float twist3 = Math.Sin(gustPhase * 2.15 + m_fPhaseOffset - 0.9) * 0.070 * m_fWindWeight;

			if (m_BoneTorso1 != -1)
				owner.SetBone(m_BoneTorso1, Vector(0, 0, Math.Clamp(baseRad * 0.35 + wave1, -0.22, 0.22)), vector.Zero, 1.0);
			if (m_BoneTorso2 != -1)
				owner.SetBone(m_BoneTorso2, Vector(0, twist2, Math.Clamp(baseRad * 0.45 + wave2, -0.28, 0.28)), vector.Zero, 1.0);
			if (m_BoneTorso3 != -1)
				owner.SetBone(m_BoneTorso3, Vector(0, twist3, Math.Clamp(baseRad * 0.55 + wave3, -0.35, 0.35)), vector.Zero, 1.0);

			// Independent fluttering sleeves with distinct phase offsets (in radians)
			float slWave = Math.Sin(gustPhase * 2.4 + m_fPhaseOffset + 1.1) * 0.11 * m_fWindWeight;
			float srWave = Math.Sin(gustPhase * 2.2 + m_fPhaseOffset - 1.3) * 0.11 * m_fWindWeight;
			if (m_BoneSleeveL != -1)
				owner.SetBone(m_BoneSleeveL, Vector(0, slWave * 0.25, Math.Clamp(baseRad * 0.60 + slWave, -0.32, 0.32)), vector.Zero, 1.0);
			if (m_BoneSleeveR != -1)
				owner.SetBone(m_BoneSleeveR, Vector(0, -srWave * 0.25, Math.Clamp(baseRad * 0.60 + srWave, -0.32, 0.32)), vector.Zero, 1.0);

			owner.Update();
			return;
		}

		// Fallback for unrigged props: gentler rigid tilt (clamped to +/- 22 deg so it never looks like a horizontal brick)
		float clampedRoll = Math.Clamp(m_fLocalRoll * 0.45, -0.38, 0.38);
		float cf = Math.Cos(clampedRoll);
		float sf = Math.Sin(clampedRoll);
		vector fmat[4];
		fmat[0] = m_vBaseRight * cf + m_vBaseUp * sf;
		fmat[1] = m_vBaseUp * cf - m_vBaseRight * sf;
		fmat[2] = m_vBaseFwd;
		fmat[3] = m_vBaseLocalPos;
		owner.SetLocalTransform(fmat);
		owner.Update();
	}

	//------------------------------------------------------------------------------------------------
	protected vector GetWorldWindVector(BaseWorld world)
	{
		float windSpeed = 2.0;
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
		float rad = windDirDeg * Math.DEG2RAD;
		return Vector(Math.Sin(rad), 0, Math.Cos(rad)) * Math.Max(windSpeed, 1.5);
	}

	//------------------------------------------------------------------------------------------------
	//! Called on server and clients when the garment is shot off / destroyed.
	//! Detaches the actual rigged garment so it falls under gravity + wind drift + bullet impulse
	//! while curling its bones inward, raycasts to the ground, and swaps to the crumpled heap on impact.
	void DetachAndDrop(vector hitDir)
	{
		if (m_bDetached)
			return;

		m_bDetached = true;
		IEntity owner = GetOwner();
		if (!owner)
			return;

		// Disable FireGeo collision immediately so it doesn't snag bullets or players mid-air
		Physics phys = owner.GetPhysics();
		if (phys)
			phys.SetInteractionLayer(0);

		// Dedicated server: simply hide and stop (no visual falling simulation needed)
		if (System.IsConsoleApp())
		{
			owner.ClearFlags(EntityFlags.VISIBLE, true);
			return;
		}

		// Capture world transform before detaching from the swinging clothesline
		vector worldMat[4];
		owner.GetWorldTransform(worldMat);

		IEntity parent = owner.GetParent();
		if (parent)
			parent.RemoveChild(owner, true);

		owner.SetWorldTransform(worldMat);

		vector windVec = GetWorldWindVector(owner.GetWorld());
		// Gentle realistic drop right below the clothesline (clamped bullet nudge + light wind drift, no launching!)
		vector horizHit = Vector(hitDir[0], 0.0, hitDir[2]);
		if (horizHit.LengthSq() > 0.001)
			horizHit.Normalize();
		vector drift = horizHit * 0.35 + Vector(windVec[0], 0.0, windVec[2]) * 0.10;
		float driftLen = drift.Length();
		if (driftLen > 0.65)
			drift = drift * (0.65 / driftLen);

		m_vFallPos = worldMat[3];
		m_vFallVel = Vector(drift[0], -0.15, drift[2]);
		m_vFallAngles = Math3D.MatrixToAngles(worldMat);

		m_fFoldSign = 1.0;
		if (Math.RandomFloat01() < 0.5)
			m_fFoldSign = -1.0;

		// Gentle pitch/roll tilt as it drops so it lays flat onto the ground naturally
		m_vFallAngVel = Vector(
			Math.RandomFloat(-35.0, 35.0),
			Math.RandomFloat(45.0, 75.0) * m_fFoldSign,
			Math.RandomFloat(55.0, 90.0) * m_fFoldSign
		);
		m_fFallTime = 0.0;
		m_fSettleTime = 0.0;
		m_iFallState = 1;

		// Always re-cache bone handles after RemoveChild / prior SetObject remap so in-air curling is live!
		CacheClothBones(owner);
		Print(string.Format("[GZ_HangingCloth] Falling start: hasBones=%1 t1=%2 t2=%3 t3=%4",
			m_bHasBones, m_BoneTorso1, m_BoneTorso2, m_BoneTorso3), LogLevel.NORMAL);

		owner.SetFlags(EntityFlags.ACTIVE, false);
		SetEventMask(owner, EntityEvent.FRAME);
	}

	//------------------------------------------------------------------------------------------------
	protected void ApplyFoldBones(IEntity owner, float airCurl, float groundFold, float flutter)
	{
		if (!m_bHasBones || !owner)
			return;

		float s = m_fFoldSign;
		// Smoothly blend from gentle air-billow curl into a deep, natural accordion fold on the ground
		float t1Roll = (0.35 * airCurl) * (1.0 - groundFold) + (0.45 * s) * groundFold + flutter * 0.4;
		float t1Yaw  = (0.12 * airCurl) * (1.0 - groundFold) + (0.28 * s) * groundFold;

		float t2Roll = (0.60 * airCurl) * (1.0 - groundFold) + (-1.05 * s) * groundFold + flutter * 0.7;
		float t2Yaw  = (-0.18 * airCurl) * (1.0 - groundFold) + (-0.42 * s) * groundFold;

		float t3Roll = (0.85 * airCurl) * (1.0 - groundFold) + (1.20 * s) * groundFold + flutter;
		float t3Yaw  = (0.24 * airCurl) * (1.0 - groundFold) + (0.55 * s) * groundFold;

		float sLRoll = (0.70 * airCurl) * (1.0 - groundFold) + (0.88 * s) * groundFold + flutter * 0.8;
		float sLYaw  = (0.30 * airCurl) * (1.0 - groundFold) + (0.65 * s) * groundFold;

		float sRRoll = (0.70 * airCurl) * (1.0 - groundFold) + (-0.62 * s) * groundFold - flutter * 0.8;
		float sRYaw  = (-0.30 * airCurl) * (1.0 - groundFold) + (-0.52 * s) * groundFold;

		if (m_BoneTorso1 != -1)
			owner.SetBone(m_BoneTorso1, Vector(0, t1Yaw, t1Roll), vector.Zero, 1.0);
		if (m_BoneTorso2 != -1)
			owner.SetBone(m_BoneTorso2, Vector(0, t2Yaw, t2Roll), vector.Zero, 1.0);
		if (m_BoneTorso3 != -1)
			owner.SetBone(m_BoneTorso3, Vector(0, t3Yaw, t3Roll), vector.Zero, 1.0);
		if (m_BoneSleeveL != -1)
			owner.SetBone(m_BoneSleeveL, Vector(0, sLYaw, sLRoll), vector.Zero, 1.0);
		if (m_BoneSleeveR != -1)
			owner.SetBone(m_BoneSleeveR, Vector(0, sRYaw, sRRoll), vector.Zero, 1.0);
	}

	//------------------------------------------------------------------------------------------------
	override void EOnFrame(IEntity owner, float timeSlice)
	{
		if (m_iFallState == 0 || m_iFallState == 3 || !owner || timeSlice <= 0)
			return;

		BaseWorld world = owner.GetWorld();
		if (!world)
			return;

		float dt = Math.Min(timeSlice, 0.05);

		// Phase 2: Smooth 0.35s ground settle & deep cloth bone fold (NO asset swap!)
		if (m_iFallState == 2)
		{
			m_fSettleTime += dt;
			float k = Math.Clamp(m_fSettleTime / 0.35, 0.0, 1.0);
			// Smoothstep ease-out
			float e = k * k * (3.0 - 2.0 * k);

			vector curMat[4];
			for (int i = 0; i < 3; i++)
			{
				curMat[i] = vector.Lerp(m_vLandStartMat[i], m_vLandTargetMat[i], e);
				curMat[i].Normalize();
			}
			// Re-orthogonalize basis cleanly
			curMat[0] = (curMat[1] * curMat[2]).Normalized();
			curMat[2] = (curMat[0] * curMat[1]).Normalized();
			curMat[3] = vector.Lerp(m_vLandStartMat[3], m_vLandTargetMat[3], e);
			owner.SetWorldTransform(curMat);

			ApplyFoldBones(owner, 1.0, e, 0.0);
			owner.Update();

			if (k >= 1.0)
			{
				m_iFallState = 3;
				ClearEventMask(owner, EntityEvent.FRAME);
			}
			return;
		}

		// Phase 1: Soft-cloth free fall directly below the line
		m_fFallTime += dt;
		vector windVec = GetWorldWindVector(world);
		vector gentleWind = Vector(windVec[0], 0.0, windVec[2]) * 0.10;
		if (gentleWind.Length() > 0.50)
			gentleWind = gentleWind.Normalized() * 0.50;

		m_vFallVel[1] = m_vFallVel[1] - 5.2 * dt;
		m_vFallVel[0] = m_vFallVel[0] + (gentleWind[0] - m_vFallVel[0]) * (3.0 * dt);
		m_vFallVel[2] = m_vFallVel[2] + (gentleWind[2] - m_vFallVel[2]) * (3.0 * dt);
		if (m_vFallVel[1] < -2.4)
			m_vFallVel[1] = -2.4;

		vector nextPos = m_vFallPos + m_vFallVel * dt;

		// Raycast downward to detect ground / floor / roof impact
		TraceParam trace = new TraceParam();
		trace.Start = m_vFallPos;
		trace.End = nextPos + Vector(0, -0.35, 0);
		trace.Flags = TraceFlags.WORLD | TraceFlags.ENTS;
		trace.Exclude = owner;

		float frac = world.TraceMove(trace, null);
		if (frac < 1.0 || m_fFallTime > 5.0)
		{
			vector hitPos = nextPos;
			vector hitNorm = Vector(0, 1, 0);
			if (frac < 1.0)
			{
				hitPos = trace.Start + (trace.End - trace.Start) * frac;
				if (trace.TraceNorm.LengthSq() > 0.01 && trace.TraceNorm[1] > 0.25)
					hitNorm = trace.TraceNorm.Normalized();
			}
			BeginGroundSettle(owner, hitPos, hitNorm);
			return;
		}

		// Continue falling: update world transform + gentle tilt
		m_vFallPos = nextPos;
		m_vFallAngles = m_vFallAngles + m_vFallAngVel * dt;
		m_vFallAngVel = m_vFallAngVel * Math.Max(0.0, 1.0 - 0.9 * dt);

		vector mat[4];
		Math3D.AnglesToMatrix(m_vFallAngles, mat);
		mat[3] = m_vFallPos;
		owner.SetWorldTransform(mat);

		float curl = Math.Clamp(m_fFallTime / 0.35, 0.0, 1.0);
		float flutter = Math.Sin(m_fFallTime * 10.0 + m_fPhaseOffset) * 0.22;
		ApplyFoldBones(owner, curl, 0.0, flutter);
		owner.Update();
	}

	//------------------------------------------------------------------------------------------------
	//! Lay the actual rigged garment flat on the ground aligned to hitNorm and fold its bones into a resting heap
	protected void BeginGroundSettle(IEntity owner, vector hitPos, vector hitNorm)
	{
		owner.GetWorldTransform(m_vLandStartMat);

		// Build a flat-lying orientation on the ground: garment's local +X (front normal) points along ground normal!
		// So the garment lays flat on the ground surface with its hanging length (-Y) stretched across the floor.
		float yaw = Math.RandomFloat(0.0, Math.PI2);
		vector flatDir = Vector(Math.Sin(yaw), 0.0, Math.Cos(yaw));
		vector gUp = hitNorm;
		vector flatRight = (gUp * flatDir).Normalized();
		vector flatFwd = (flatRight * gUp).Normalized();

		// Local X = front face -> gUp (or -gUp), Local Y = up -> flatFwd, Local Z = width -> flatRight
		m_vLandTargetMat[0] = gUp * m_fFoldSign;
		m_vLandTargetMat[1] = flatFwd;
		m_vLandTargetMat[2] = flatRight * m_fFoldSign;
		// Offset slightly along ground normal + backward along garment length so center sits right at hitPos
		m_vLandTargetMat[3] = hitPos + gUp * 0.045 + flatFwd * 0.32;

		m_fSettleTime = 0.0;
		m_iFallState = 2;
	}
}

//------------------------------------------------------------------------------------------------
[ComponentEditorProps(category: "Shashpul/Clothesline", description: "Damage handler for a hanging cloth prop: kicks on hit, detaches and drops debris when destroyed")]
class GZ_HangingClothDestructionComponentClass : SCR_DamageManagerComponentClass
{
}

class GZ_HangingClothDestructionComponent : SCR_DamageManagerComponent
{
	protected vector m_vLastHitDir = vector.Zero;

	//------------------------------------------------------------------------------------------------
	override void OnDamage(notnull BaseDamageContext damageContext)
	{
		super.OnDamage(damageContext);
		m_vLastHitDir = damageContext.hitDirection;
		Print(string.Format("[GZ_HangingCloth] OnDamage: dmg=%1 state=%2", damageContext.damageValue, GetState()), LogLevel.NORMAL);

		IEntity owner = GetOwner();
		if (!owner)
			return;

		GZ_HangingClothComponent cloth = GZ_HangingClothComponent.Cast(owner.FindComponent(GZ_HangingClothComponent));
		if (!cloth || cloth.IsDetached())
			return;

		// Kick the garment in the direction of the bullet impact
		vector localDir = owner.VectorToLocal(damageContext.hitDirection);
		float sign = 1.0;
		if (localDir[0] < 0)
			sign = -1.0;

		float kick = Math.Clamp(damageContext.damageValue * 0.12, 1.0, 4.5) * sign;
		cloth.ApplyHitImpulse(kick);

		// Trigger visible see-through torn/ripped state once health drops below threshold
		if (!cloth.IsTorn() && GetHealthScaled() <= cloth.m_fTearHealthRatio)
			cloth.ApplyTornState();
	}

	//------------------------------------------------------------------------------------------------
	override void OnDamageStateChanged(EDamageState newState, EDamageState previousDamageState, bool isJIP)
	{
		super.OnDamageStateChanged(newState, previousDamageState, isJIP);
		if (newState != EDamageState.DESTROYED)
			return;

		IEntity owner = GetOwner();
		if (!owner)
			return;

		GZ_HangingClothComponent cloth = GZ_HangingClothComponent.Cast(owner.FindComponent(GZ_HangingClothComponent));
		if (cloth)
			cloth.DetachAndDrop(m_vLastHitDir);
	}
}
