[ComponentEditorProps(category: "GameScripted/Destruction", description: "Tunnel support: each blast brings the roof down by exactly one stage; a collapse can be dug out again")]
class GZ_TunnelCollapseComponentClass : SCR_DestructionMultiPhaseComponentClass
{
	[Attribute("500", UIWidgets.EditBox, "Smallest hit, after the hit zone's multipliers, that moves the support to its next state", category: "Tunnel Collapse")]
	float m_fMinBlastDamage;

	[Attribute("1", UIWidgets.EditBox, "Seconds after a change of state in which further hits count as the same blast", category: "Tunnel Collapse")]
	float m_fSameBlastTime;

	[Attribute("0", UIWidgets.Slider, "Chance that the first blast skips the first fallen state (0 = never, 1 = always)", "0 1 0.05", category: "Tunnel Collapse")]
	float m_fSkipFirstChance;

	[Attribute("0", UIWidgets.EditBox, "Phase number (2 or higher) that is an alternative to the phase before it, e.g. a second breach: going to the phase before it picks one of the two at random, and the one that was not picked is skipped. 0 = no alternative", category: "Tunnel Collapse")]
	int m_iAlternativePhase;

	[Attribute("0.5", UIWidgets.Slider, "Chance that the alternative phase is taken instead of the phase before it", "0 1 0.05", category: "Tunnel Collapse")]
	float m_fAlternativeChance;

	[Attribute("1", UIWidgets.CheckBox, "The last state of this support can be dug out with an entrenching tool", category: "Tunnel Collapse")]
	bool m_bDigWhenLast;

	// ---- walls in a row (dirt walls). Their states are: standing, cracked, breach that stands at the origin end and is
	// down at the far end, breach the other way round (= the alternative phase), rubble (last). A blast takes down as many
	// neighbours as a gap for people needs, and no end that is down is left beside a standing wall.

	[Attribute("0", UIWidgets.EditBox, "Length of this wall piece along its X axis from the origin, metres. More than 0 makes it a wall piece: it breaches together with its neighbours, and the alternative phase is picked by the side that comes down, not by chance. 0 = not a wall", category: "Wall Collapse")]
	float m_fWallLength;

	[Attribute("1.05", UIWidgets.EditBox, "How far from its standing end the slope of a breached piece reaches the ground, metres", category: "Wall Collapse")]
	float m_fWallSlopeFoot;

	[Attribute("0.5", UIWidgets.EditBox, "How far this piece runs into the next one, metres (of two pieces the shorter one counts)", category: "Wall Collapse")]
	float m_fWallOverlap;

	[Attribute("1.15", UIWidgets.EditBox, "Smallest gap between the feet of the two slopes, metres; neighbours come down until it is reached. A player needs about 1 m of it", category: "Wall Collapse")]
	float m_fWallGap;

	[Attribute("0", UIWidgets.EditBox, "State digging leaves behind: 0 = rebuilt and standing, 1 = first fallen state, 2 = second (never the last one itself)", category: "Tunnel Collapse")]
	int m_iDugPhase;

	// ---- effects of a step down (every machine; not on digging out). They come on top of the base class's
	// m_DestroySpawnObjects and m_eMaterialSoundType, which still play as before.

	[Attribute("1", UIWidgets.CheckBox, "Play the collapse effects below at every step down (sound, dirt blast, wood, dirt trickling from the ceiling)", category: "Tunnel Collapse FX")]
	bool m_bCollapseFx;

	[Attribute("0", UIWidgets.CheckBox, "Print what the collapse effects did (sound played, ceiling points found)", category: "Tunnel Collapse FX")]
	bool m_bCollapseFxLog;

	[Attribute("0 0.5 0", UIWidgets.Coords, "Where the sound and the blast start, in the support's own space", params: "inf inf purpose=coords space=entity", category: "Tunnel Collapse FX")]
	vector m_vCollapseFxOffset;

	[Attribute("{830C9FF9A2B7E422}Sounds/Tunnels/Collapse/GZ_Tunnel_Collapse.acp", UIWidgets.ResourceNamePicker, "Sound project of the collapse rumble (empty = no sound)", "acp", category: "Tunnel Collapse FX")]
	ResourceName m_sCollapseSoundProject;

	[Attribute("SOUND_GZ_TUNNEL_COLLAPSE", UIWidgets.EditBox, "Sound event in that project; its bank picks one of the takes at random", category: "Tunnel Collapse FX")]
	string m_sCollapseSoundEvent;

	[Attribute("{3FB799A590B3F811}Particles/Blasts/Blast_big_dirt.ptc", UIWidgets.ResourceNamePicker, "Particle effect played at every step down (empty = none)", "ptc", category: "Tunnel Collapse FX")]
	ResourceName m_sCollapseBlastParticle;

	[Attribute("0.5", UIWidgets.Slider, "Chance of one breaking-wood effect (picked at random from the three below) at a step down", "0 1 0.05", category: "Tunnel Collapse FX")]
	float m_fCollapseWoodChance;

	[Attribute("{3648A5EB119BD17C}Particles/Props/Dest_Prop_Wood_Large.ptc", UIWidgets.ResourceNamePicker, "Breaking-wood effect 1 (empty = not used)", "ptc", category: "Tunnel Collapse FX")]
	ResourceName m_sCollapseWoodParticle1;

	[Attribute("{63D673751320F318}Particles/Props/Dest_Prop_Wood_Medium.ptc", UIWidgets.ResourceNamePicker, "Breaking-wood effect 2 (empty = not used)", "ptc", category: "Tunnel Collapse FX")]
	ResourceName m_sCollapseWoodParticle2;

	[Attribute("{9C84ADCEEE4B44CB}Particles/Props/Dest_Wooden_Pole.ptc", UIWidgets.ResourceNamePicker, "Breaking-wood effect 3 (empty = not used)", "ptc", category: "Tunnel Collapse FX")]
	ResourceName m_sCollapseWoodParticle3;

	[Attribute("{AC973A683C5D033D}Particles/Enviroment/Dirt/GZ_Ceiling_Dirt_Trickle.ptc", UIWidgets.ResourceNamePicker, "Dirt trickling from the ceiling near the support after a step down (empty = none)", "ptc", category: "Tunnel Collapse FX")]
	ResourceName m_sCeilingDirtParticle;

	[Attribute("5", UIWidgets.EditBox, "How many ceiling points get trickling dirt (0 = none)", "0 20 1", category: "Tunnel Collapse FX")]
	int m_iCeilingDirtCount;

	[Attribute("4", UIWidgets.EditBox, "How far along the tunnel (both ways, metres) the ceiling points may be", "0 20 0.1", category: "Tunnel Collapse FX")]
	float m_fCeilingDirtRadius;

	[Attribute("0.45", UIWidgets.EditBox, "How far across the tunnel (each side of the middle, metres) the ceiling points may be", "0 3 0.05", category: "Tunnel Collapse FX")]
	float m_fCeilingDirtHalfWidth;

	[Attribute("1.2", UIWidgets.EditBox, "Height above the support's origin (metres) from which the ceiling is looked for", "0 5 0.1", category: "Tunnel Collapse FX")]
	float m_fCeilingDirtSearchFrom;

	[Attribute("3", UIWidgets.EditBox, "How far up (metres) the ceiling is looked for; no ceiling within this, no dirt there", "0.2 20 0.1", category: "Tunnel Collapse FX")]
	float m_fCeilingDirtSearchUp;

	[Attribute("3.75", UIWidgets.EditBox, "Seconds the dirt keeps trickling (each point varies by up to a third, never past 5 s: user 2026-12-22; the effect itself also stops at 5 s)", "0 5 0.25", category: "Tunnel Collapse FX")]
	float m_fCeilingDirtDuration;

	[Attribute("1.5", UIWidgets.EditBox, "Longest delay (seconds) before a point starts trickling, so they do not all start at once", "0 10 0.1", category: "Tunnel Collapse FX")]
	float m_fCeilingDirtMaxDelay;

	[Attribute("{AFAAF9577AA792E0}Sounds/Tunnels/Collapse/GZ_Tunnel_Trickle.acp", UIWidgets.ResourceNamePicker, "Sound project of the trickling debris at each ceiling point; it stops with the dirt (empty = no sound)", "acp", category: "Tunnel Collapse FX")]
	ResourceName m_sCeilingDirtSoundProject;

	[Attribute("SOUND_GZ_TUNNEL_TRICKLE", UIWidgets.EditBox, "Sound event in that project; its bank picks one of the takes at random", category: "Tunnel Collapse FX")]
	string m_sCeilingDirtSoundEvent;
}

//------------------------------------------------------------------------------------------------
//! A multi-phase destructible that is not worn down by damage: one blast, one state, however big the charge.
//! The hit zone's multipliers still decide what counts (only explosives, for the supports). The states and their
//! models are the usual damage phases; their health values are not used.
//! DigOut() (GZ_TunnelDigUserAction) takes it back out of the last state, so nobody stays walled in.
class GZ_TunnelCollapseComponent : SCR_DestructionMultiPhaseComponent
{
	protected float m_fLastStepTime = -1000000;
	protected static const float CEILING_DIRT_MAX_SECONDS = 5; // user 2026-12-22: trickle 5 s at most

	//------------------------------------------------------------------------------------------------
	override void OnDamage(notnull BaseDamageContext damageContext)
	{
		if (IsProxy() || GetOwner().IsDeleted())
			return;

		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		HitZone zone = GetDefaultHitZone();
		if (!data || !zone)
			return;

		float maxHealth = zone.GetMaxHealth();
		float lost = maxHealth - zone.GetHealth();
		zone.SetHealth(maxHealth); // it never dies of damage, the states are counted here

		if (lost < data.m_fMinBlastDamage || IsSameBlast(data))
			return;

		int last = GetNumDamagePhases() - 1;
		int phase = GetDamagePhase();
		if (phase >= last)
			return;

		int next = phase + 1;
		if (phase == 0 && next < last && Math.RandomFloat01() < data.m_fSkipFirstChance)
			next++;

		if (IsWall(data) && next > 1)
		{
			BreachWall(data, damageContext, lost);
			return;
		}

		// two alternative phases (two kinds of breach): the one before the alternative is taken with the rest of the chance,
		// from either of them the next state is the one after the pair
		int alt = data.m_iAlternativePhase;
		if (alt >= 2 && alt < last)
		{
			if (phase == alt - 1)
				next = alt + 1;
			else if (next == alt - 1 && Math.RandomFloat01() < data.m_fAlternativeChance)
				next = alt;
		}

		StepTo(data, next, damageContext, lost);
	}

	//------------------------------------------------------------------------------------------------
	//! Server: goes to a state, with everything that belongs to it (sound, debris, effects, clients)
	protected void StepTo(notnull GZ_TunnelCollapseComponentClass data, int next, notnull BaseDamageContext damageContext, float lost)
	{
		int phase = GetDamagePhase();
		HitZone zone = GetDefaultHitZone();
		if (!zone)
			return;

		float maxHealth = zone.GetMaxHealth();
		m_fLastStepTime = GetOwner().GetWorld().GetWorldTime();

		SCR_DestructionHitInfo hitInfo = CreateDestructionHitInfo(false, maxHealth, lost, damageContext.damageType, damageContext.hitPosition, damageContext.hitDirection, damageContext.hitNormal);
		if (data.m_eMaterialSoundType > 0)
			SCR_DestructionUtility.PlaySound(GetOwner(), data.m_eMaterialSoundType, GetNumDamagePhases(), phase);

		SCR_DestructionUtility.SpawnDestroyObjects(GetOwner(), data.m_DestroySpawnObjects, hitInfo);
		GoToDamagePhase(next, true);
		ReplicateDestructibleState(next);

		// own effects: here for the server's own player, by RPC for everybody else (the base state RPC only carries
		// the base effects). One seed, so every machine picks the same wood effect and ceiling points.
		if (data.m_bCollapseFx)
		{
			int fxSeed = Math.RandomInt(1, 1000000);
			PlayCollapseFx(fxSeed);
			Rpc(RPC_CollapseFx, fxSeed);
		}

		if (data.m_bDestroyChildrenWhenDestroyed)
			DeleteDestructibleChildrenDelayed();

		GetDestructionBaseData().DeleteHitInfo();
	}

	//------------------------------------------------------------------------------------------------
	//! Is it a piece of a wall that breaches together with its neighbours?
	protected static bool IsWall(notnull GZ_TunnelCollapseComponentClass data)
	{
		return data.m_fWallLength > 0 && data.m_iAlternativePhase >= 2;
	}

	//------------------------------------------------------------------------------------------------
	//! The data of a wall piece, null when it is none
	GZ_TunnelCollapseComponentClass GetWallData()
	{
		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		if (!data || !IsWall(data))
			return null;

		return data;
	}

	//------------------------------------------------------------------------------------------------
	//! Does the wall still stand at this end? 0 = origin, 1 = far end
	bool IsEndStanding(notnull GZ_TunnelCollapseComponentClass data, int end)
	{
		int phase = GetDamagePhase();
		if (phase < data.m_iAlternativePhase - 1)
			return true;

		if (end == 0)
			return phase == data.m_iAlternativePhase - 1;

		return phase == data.m_iAlternativePhase;
	}

	//------------------------------------------------------------------------------------------------
	//! Where an end of the piece is, and which way the wall would go on from there
	void GetWallEnd(notnull GZ_TunnelCollapseComponentClass data, int end, out vector position, out vector outward)
	{
		vector mat[4];
		GetOwner().GetTransform(mat);
		outward = mat[0].Normalized();
		position = mat[3];
		if (end == 1)
			position = mat[3] + outward * data.m_fWallLength;
		else
			outward = outward * -1;
	}

	//------------------------------------------------------------------------------------------------
	//! The wall piece that joins this one at an end. `otherEnd` is the end of that piece lying in this one.
	GZ_TunnelCollapseComponent FindWallNeighbour(notnull GZ_TunnelCollapseComponentClass data, int end, out int otherEnd)
	{
		vector position, outward;
		GetWallEnd(data, end, position, outward);

		GZ_WallPieceQuery query = new GZ_WallPieceQuery();
		GetOwner().GetWorld().QueryEntitiesBySphere(position + vector.Up, 1.5, query.OnEntity, null, EQueryEntitiesFlags.ALL);

		GZ_TunnelCollapseComponent best;
		float bestDistance = 0.4; // how far a joint may be off the usual overlap
		foreach (GZ_TunnelCollapseComponent piece : query.m_aPieces)
		{
			if (piece == this)
				continue;

			GZ_TunnelCollapseComponentClass other = piece.GetWallData();
			if (!other)
				continue;

			float overlap = Math.Min(data.m_fWallOverlap, other.m_fWallOverlap);
			for (int i = 0; i < 2; i++)
			{
				vector otherPosition, otherOutward;
				piece.GetWallEnd(other, i, otherPosition, otherOutward);
				if (vector.Dot(outward, otherOutward) > 0.3) // that end points the same way: it is the far one
					continue;

				if (Math.AbsFloat(otherPosition[1] - position[1]) > 1.2)
					continue;

				float off = Math.AbsFloat(vector.DistanceXZ(otherPosition, position) - overlap);
				if (off < bestDistance)
				{
					bestDistance = off;
					best = piece;
					otherEnd = i;
				}
			}
		}

		return best;
	}

	//------------------------------------------------------------------------------------------------
	//! Server: takes the wall down at the ends that are not to stand (what is down already stays down)
	void LowerWall(bool standOrigin, bool standFar, notnull BaseDamageContext damageContext, float lost)
	{
		GZ_TunnelCollapseComponentClass data = GetWallData();
		if (!data || IsProxy() || GetOwner().IsDeleted())
			return;

		standOrigin = standOrigin && IsEndStanding(data, 0);
		standFar = standFar && IsEndStanding(data, 1);
		if (standOrigin && standFar)
			return;

		int next = GetNumDamagePhases() - 1;
		if (standOrigin)
			next = data.m_iAlternativePhase - 1;
		else if (standFar)
			next = data.m_iAlternativePhase;

		if (next > GetDamagePhase())
			StepTo(data, next, damageContext, lost);
	}

	//------------------------------------------------------------------------------------------------
	//! Server: a breach people can walk through. The pieces between the two outer ones come down completely, the outer
	//! ones slope down towards the gap.
	protected void BreachWall(notnull GZ_TunnelCollapseComponentClass data, notnull BaseDamageContext damageContext, float lost)
	{
		if (GetDamagePhase() >= data.m_iAlternativePhase - 1)
		{
			// a breach is hit again: the rest of it falls, and what stood beside it now slopes down to it
			for (int end = 0; end < 2; end++)
			{
				int otherEnd;
				GZ_TunnelCollapseComponent beside = FindWallNeighbour(data, end, otherEnd);
				if (beside)
					beside.LowerWall(otherEnd != 0, otherEnd != 1, damageContext, lost);
			}

			LowerWall(false, false, damageContext, lost);
			return;
		}

		// index 0: the side of the origin end, 1: the side of the far end
		array<GZ_TunnelCollapseComponent> pieces = {this};
		GZ_TunnelCollapseComponent outer[2];
		int outerEnd[2];
		bool closed[2];
		outer[0] = this;
		outer[1] = this;
		outerEnd[1] = 1;

		float length = data.m_fWallLength;
		float gap;

		// start with the side that was hit
		vector local = GetOwner().CoordToLocal(damageContext.hitPosition);
		int side = 0;
		if (local[0] > data.m_fWallLength * 0.5)
			side = 1;

		for (int turn = 0; turn < 12; turn++)
		{
			if (closed[side])
				side = 1 - side;
			if (closed[side])
				break;

			GZ_TunnelCollapseComponentClass from = outer[side].GetWallData();
			int joined;
			GZ_TunnelCollapseComponent next = outer[side].FindWallNeighbour(from, outerEnd[side], joined);
			if (!next || pieces.Contains(next))
			{
				closed[side] = true;
				continue;
			}

			GZ_TunnelCollapseComponentClass to = next.GetWallData();
			length += to.m_fWallLength - Math.Min(from.m_fWallOverlap, to.m_fWallOverlap);
			pieces.Insert(next);
			outer[side] = next;
			outerEnd[side] = 1 - joined;

			gap = length;
			for (int i = 0; i < 2; i++)
			{
				GZ_TunnelCollapseComponentClass last = outer[i].GetWallData();
				if (outer[i].IsEndStanding(last, outerEnd[i]))
					gap -= last.m_fWallSlopeFoot;
			}

			if (gap >= data.m_fWallGap)
				break;

			side = 1 - side;
		}

		// a short wall between two gates or corners: nothing of it can be left standing
		bool wide = gap >= data.m_fWallGap;
		foreach (GZ_TunnelCollapseComponent piece : pieces)
		{
			bool standOrigin, standFar;
			for (int j = 0; j < 2; j++)
			{
				if (!wide || piece != outer[j])
					continue;

				if (outerEnd[j] == 0)
					standOrigin = true;
				else
					standFar = true;
			}

			piece.LowerWall(standOrigin, standFar, damageContext, lost);
		}
	}

	//------------------------------------------------------------------------------------------------
	[RplRpc(RplChannel.Reliable, RplRcver.Broadcast)]
	protected void RPC_CollapseFx(int seed)
	{
		PlayCollapseFx(seed);
	}

	//------------------------------------------------------------------------------------------------
	//! Sound, dirt blast, maybe breaking wood, and dirt trickling from the ceiling nearby. Local only (any machine).
	protected void PlayCollapseFx(int seed)
	{
		if (System.IsConsoleApp())
			return; // dedicated server: nobody to see or hear it

		IEntity owner = GetOwner();
		if (!owner || owner.IsDeleted())
			return;

		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(owner));
		if (!data || !data.m_bCollapseFx)
			return;

		RandomGenerator rng = new RandomGenerator();
		rng.SetSeed(seed);

		vector centre = owner.CoordToParent(data.m_vCollapseFxOffset);
		bool sound = PlayCollapseSound(data, centre);

		SpawnFxParticleAt(data.m_sCollapseBlastParticle, centre);

		if (rng.RandFloat01() < data.m_fCollapseWoodChance)
		{
			array<ResourceName> woods = {};
			if (!data.m_sCollapseWoodParticle1.IsEmpty())
				woods.Insert(data.m_sCollapseWoodParticle1);
			if (!data.m_sCollapseWoodParticle2.IsEmpty())
				woods.Insert(data.m_sCollapseWoodParticle2);
			if (!data.m_sCollapseWoodParticle3.IsEmpty())
				woods.Insert(data.m_sCollapseWoodParticle3);

			if (!woods.IsEmpty())
			{
				vector mat[4];
				owner.GetTransform(mat);
				mat[3] = centre;
				SpawnFxParticle(woods[rng.RandInt(0, woods.Count())], mat);
			}
		}

		int found = StartCeilingDirt(data, rng);

		if (data.m_bCollapseFxLog)
			Print(string.Format("[GZ_TunnelCollapse] %1 phase %2: sound %3, ceiling dirt at %4 of %5 points", owner.GetName(), GetDamagePhase(), sound, found, data.m_iCeilingDirtCount), LogLevel.NORMAL);
	}

	//------------------------------------------------------------------------------------------------
	//! One-shot through the sound manager, as the base destructibles play theirs (SCR_DestructionUtility.PlaySound)
	protected bool PlayCollapseSound(notnull GZ_TunnelCollapseComponentClass data, vector position)
	{
		if (data.m_sCollapseSoundProject.IsEmpty() || data.m_sCollapseSoundEvent.IsEmpty())
			return false;

		IEntity owner = GetOwner();
		SCR_SoundManagerModule soundManager = SCR_SoundManagerModule.GetInstance(owner.GetWorld());
		if (!soundManager)
			return false;

		SCR_AudioSourceConfiguration config = new SCR_AudioSourceConfiguration();
		config.m_sSoundProject = data.m_sCollapseSoundProject;
		config.m_sSoundEventName = data.m_sCollapseSoundEvent;
		config.m_eFlags = EAudioSourceConfigurationFlag.Static | EAudioSourceConfigurationFlag.FinishWhenEntityDestroyed;

		SCR_AudioSource audioSource = soundManager.CreateAudioSource(owner, config, position);
		if (!audioSource)
			return false; // out of earshot

		soundManager.PlayAudioSource(audioSource);
		return true;
	}

	//------------------------------------------------------------------------------------------------
	protected static ParticleEffectEntity SpawnFxParticleAt(ResourceName particle, vector position)
	{
		vector mat[4];
		Math3D.MatrixIdentity4(mat);
		mat[3] = position;
		return SpawnFxParticle(particle, mat);
	}

	//------------------------------------------------------------------------------------------------
	protected static ParticleEffectEntity SpawnFxParticle(ResourceName particle, vector mat[4])
	{
		if (particle.IsEmpty())
			return null;

		ParticleEffectEntitySpawnParams spawnParams = new ParticleEffectEntitySpawnParams();
		spawnParams.Transform = mat;
		spawnParams.UseFrameEvent = true;
		return ParticleEffectEntity.SpawnParticleEffect(particle, spawnParams);
	}

	//------------------------------------------------------------------------------------------------
	//! Picks points along the tunnel near the support, looks straight up from each for the ceiling and starts the
	//! trickle there a little later. A point whose way from the middle is blocked is pulled back in front of the wall.
	//! \return how many points found a ceiling
	protected int StartCeilingDirt(notnull GZ_TunnelCollapseComponentClass data, notnull RandomGenerator rng)
	{
		if (data.m_sCeilingDirtParticle.IsEmpty() || data.m_iCeilingDirtCount <= 0 || data.m_fCeilingDirtDuration <= 0)
			return 0;

		IEntity owner = GetOwner();
		BaseWorld world = owner.GetWorld();
		vector from = owner.CoordToParent(Vector(0, data.m_fCeilingDirtSearchFrom, 0));
		int found;

		for (int i = 0; i < data.m_iCeilingDirtCount; i++)
		{
			vector pick = Vector(rng.RandFloatXY(-data.m_fCeilingDirtHalfWidth, data.m_fCeilingDirtHalfWidth), data.m_fCeilingDirtSearchFrom, rng.RandFloatXY(-data.m_fCeilingDirtRadius, data.m_fCeilingDirtRadius));
			vector point = owner.CoordToParent(pick);
			float delay = rng.RandFloatXY(0, data.m_fCeilingDirtMaxDelay);
			float duration = Math.Min(data.m_fCeilingDirtDuration * rng.RandFloatXY(0.67, 1.33), CEILING_DIRT_MAX_SECONDS);

			// along the tunnel first: stop short of a wall or a bend
			vector along = point - from;
			float length = along.Length();
			if (length > 0.05)
			{
				TraceParam side = new TraceParam();
				side.Start = from;
				side.End = point;
				side.Flags = TraceFlags.ENTS;
				side.Exclude = owner;
				float share = world.TraceMove(side, null);
				if (share < 1)
					point = from + along * Math.Max(share - 0.3 / length, 0);
			}

			TraceParam up = new TraceParam();
			up.Start = point;
			up.End = point + vector.Up * data.m_fCeilingDirtSearchUp;
			up.Flags = TraceFlags.ENTS;
			up.Exclude = owner;
			float hit = world.TraceMove(up, null);
			if (hit >= 1 || ChimeraCharacter.Cast(up.TraceEnt))
				continue; // open sky, or somebody's head

			vector ceiling = point + vector.Up * (data.m_fCeilingDirtSearchUp * hit - 0.02);
			found++;
			GetGame().GetCallqueue().CallLater(SpawnCeilingDirt, delay * 1000, false, ceiling, duration);
		}

		return found;
	}

	//------------------------------------------------------------------------------------------------
	protected void SpawnCeilingDirt(vector position, float duration)
	{
		IEntity owner = GetOwner();
		if (!owner || owner.IsDeleted())
			return;

		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(owner));
		if (!data)
			return;

		ParticleEffectEntity dirt = SpawnFxParticleAt(data.m_sCeilingDirtParticle, position);
		SCR_AudioSource sound = PlayTrickleSound(data, position);
		if (dirt || sound)
			GetGame().GetCallqueue().CallLater(StopCeilingDirt, duration * 1000, false, dirt, sound);
	}

	//------------------------------------------------------------------------------------------------
	//! Trickling debris at one ceiling point; null when there is none or nobody is in earshot
	protected SCR_AudioSource PlayTrickleSound(notnull GZ_TunnelCollapseComponentClass data, vector position)
	{
		if (data.m_sCeilingDirtSoundProject.IsEmpty() || data.m_sCeilingDirtSoundEvent.IsEmpty())
			return null;

		IEntity owner = GetOwner();
		SCR_SoundManagerModule soundManager = SCR_SoundManagerModule.GetInstance(owner.GetWorld());
		if (!soundManager)
			return null;

		SCR_AudioSourceConfiguration config = new SCR_AudioSourceConfiguration();
		config.m_sSoundProject = data.m_sCeilingDirtSoundProject;
		config.m_sSoundEventName = data.m_sCeilingDirtSoundEvent;
		config.m_eFlags = EAudioSourceConfigurationFlag.Static | EAudioSourceConfigurationFlag.FinishWhenEntityDestroyed;

		SCR_AudioSource audioSource = soundManager.CreateAudioSource(owner, config, position);
		if (!audioSource)
			return null;

		soundManager.PlayAudioSource(audioSource);
		return audioSource;
	}

	//------------------------------------------------------------------------------------------------
	//! Stops the emission (the grains still falling land, then the effect deletes itself) and fades the sound out
	protected void StopCeilingDirt(ParticleEffectEntity dirt, SCR_AudioSource sound)
	{
		if (dirt && !dirt.IsDeleted())
			dirt.StopEmission();

		if (sound)
			sound.Terminate();
	}

	//------------------------------------------------------------------------------------------------
	//! Calls still queued for this component must not outlive it. A trickle left running ends by itself
	//! (the effect's own 5 s emitting time; the sound sample is 5 s long); the particles are not touched here, the world may be going down.
	//! In OnDelete, not in a destructor (2026-12-22): naming this component's own methods in its destructor made references to
	//! an object already being freed; every support frame the catalog rebuild spawned and deleted damaged the Workbench's memory,
	//! and the next Play or rebuild crashed
	override void OnDelete(IEntity owner)
	{
		ArmaReforgerScripted game = GetGame();
		if (game)
		{
			ScriptCallQueue queue = game.GetCallqueue();
			if (queue)
			{
				queue.Remove(SpawnCeilingDirt);
				queue.Remove(StopCeilingDirt);
			}
		}

		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected bool IsSameBlast(notnull GZ_TunnelCollapseComponentClass data)
	{
		return GetOwner().GetWorld().GetWorldTime() - m_fLastStepTime < data.m_fSameBlastTime * 1000;
	}

	//------------------------------------------------------------------------------------------------
	//! Is it in the state that shuts the tunnel and may be dug out? (any machine)
	bool CanDig()
	{
		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		if (!data || !data.m_bDigWhenLast)
			return false;

		int phase = GetDamagePhase();
		return phase > 0 && phase == GetNumDamagePhases() - 1;
	}

	//------------------------------------------------------------------------------------------------
	//! Server: takes the support back to the dug state and tells the clients
	void DigOut()
	{
		if (IsProxy() || !CanDig())
			return;

		GZ_TunnelCollapseComponentClass data = GZ_TunnelCollapseComponentClass.Cast(GetComponentData(GetOwner()));
		int phase = Math.ClampInt(data.m_iDugPhase, 0, GetDamagePhase() - 1);

		// a charge that went off during the digging must not count as the one that brought it down
		m_fLastStepTime = -1000000;

		ApplyDugPhase(phase);
		Rpc(RPC_DugOut, phase);
	}

	//------------------------------------------------------------------------------------------------
	[RplRpc(RplChannel.Reliable, RplRcver.Broadcast)]
	protected void RPC_DugOut(int phase)
	{
		ApplyDugPhase(phase);
	}

	//------------------------------------------------------------------------------------------------
	//! GoToDamagePhase changes no model on the way back to phase 0: the original one is put back here.
	//! Somebody joining later gets phase 0 as the prefab spawns, which is the same.
	protected void ApplyDugPhase(int phase)
	{
		if (phase > 0)
		{
			GoToDamagePhase(phase, false);
			return;
		}

		ResourceName original = GetOriginalResourceName();
		GetGame().GetCallqueue().Remove(ChangeModel);
		GoToDamagePhase(0, false);
		if (!original.IsEmpty())
			ChangeModel(original);
	}
}

//------------------------------------------------------------------------------------------------
//! Collects the collapsing pieces around a point (callback of QueryEntitiesBySphere)
class GZ_WallPieceQuery
{
	ref array<GZ_TunnelCollapseComponent> m_aPieces = {};

	//------------------------------------------------------------------------------------------------
	bool OnEntity(IEntity entity)
	{
		GZ_TunnelCollapseComponent piece = GZ_TunnelCollapseComponent.Cast(entity.FindComponent(GZ_TunnelCollapseComponent));
		if (piece && !m_aPieces.Contains(piece))
			m_aPieces.Insert(piece);

		return true;
	}
}
