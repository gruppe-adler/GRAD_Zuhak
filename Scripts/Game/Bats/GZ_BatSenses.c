//! A grenade, rocket or shell on its way
class GZ_BatShell
{
	IEntity m_Entity;
	BaseTriggerComponent m_Trigger;
	vector m_vPos;
	float m_fUntil;		// s, forgotten after this
	float m_fRadius;	// m, 4 = a hand grenade
}

//! What the bats of this machine hear and see. Independent of the birds: nothing here needs their scripts
class GZ_BatSenses
{
	protected static ref array<GZ_BatRoostEntity> s_aRoosts;
	protected static bool s_bBlasts;
	protected static ref array<ref GZ_BatShell> s_aShells;
	protected static float s_fWatched;

	//------------------------------------------------------------------------------------------------
	static void Add(notnull GZ_BatRoostEntity roost)
	{
		if (!s_aRoosts)
			s_aRoosts = {};
		if (!s_aRoosts.Contains(roost))
			s_aRoosts.Insert(roost);
		if (!s_bBlasts)
		{
			SCR_ExplosionAmmoEffect.GetOnExplosionAmmoEffect().Insert(OnBlast);
			s_bBlasts = true;
		}
	}

	//------------------------------------------------------------------------------------------------
	static void Remove(GZ_BatRoostEntity roost)
	{
		if (!s_aRoosts)
			return;
		s_aRoosts.RemoveItem(roost);
		if (s_aRoosts.IsEmpty() && s_aShells)
			s_aShells.Clear();
	}

	//------------------------------------------------------------------------------------------------
	protected static void OnBlast(IEntity hit, inout vector mat[3], IEntity source, notnull Instigator instigator, string collider, float speed)
	{
		Blast(mat[0], 12);
	}

	//------------------------------------------------------------------------------------------------
	//! Follows something that may explode. The game tells scripts of artillery shells only, not of grenades and rockets
	static void Follow(IEntity projectile)
	{
		if (!projectile || !s_aRoosts || s_aRoosts.IsEmpty())
			return;
		EntityPrefabData data = projectile.GetPrefabData();
		if (data)
		{
			string name = data.GetPrefabName();
			if (name.Contains("Flare") || name.Contains("Smoke") || name.Contains("Illum") || name.Contains("Practice"))
				return;
		}
		// bullets: they have no trigger or weigh nothing
		BaseTriggerComponent trigger = BaseTriggerComponent.Cast(projectile.FindComponent(BaseTriggerComponent));
		ProjectileMoveComponent mover = ProjectileMoveComponent.Cast(projectile.FindComponent(ProjectileMoveComponent));
		if (!trigger || !mover)
			return;
		float mass = 0;
		BaseContainer source = mover.GetComponentSource(projectile);
		if (source)
			source.Get("Mass", mass);
		if (mass < 0.1)
			return;

		if (!s_aShells)
			s_aShells = {};
		if (s_aShells.Count() > 30)
			s_aShells.RemoveOrdered(0);
		GZ_BatShell shell = new GZ_BatShell();
		shell.m_Entity = projectile;
		shell.m_Trigger = trigger;
		shell.m_vPos = projectile.GetOrigin();
		shell.m_fUntil = projectile.GetWorld().GetWorldTime() * 0.001 + 40;
		shell.m_fRadius = Math.Clamp(4 * Math.Pow(mass / 0.4, 0.333), 2, 25);
		s_aShells.Insert(shell);
	}

	//------------------------------------------------------------------------------------------------
	//! First it kills, then the others hear it
	static void Blast(vector pos, float radius)
	{
		foreach (GZ_BatRoostEntity roost : s_aRoosts)
		{
			if (roost)
				roost.Blast(pos, radius);
		}
		Noise(pos, 2.5, null);
	}

	//------------------------------------------------------------------------------------------------
	//! A bullet. Within the size of a cave it flies straight and is there at once
	static void Shot(IEntity projectile, IEntity weapon)
	{
		if (!projectile || !s_aRoosts || s_aRoosts.IsEmpty())
			return;
		ProjectileMoveComponent mover = ProjectileMoveComponent.Cast(projectile.FindComponent(ProjectileMoveComponent));
		if (!mover)
			return;
		float mass = 0.01;
		BaseContainer source = mover.GetComponentSource(projectile);
		if (source)
			source.Get("Mass", mass);
		if (mass >= 0.1)
			return;

		vector mat[4];
		projectile.GetWorldTransform(mat);
		vector dir = mover.GetVelocity();
		if (dir.LengthSq() < 1)
			dir = mat[2];
		dir.Normalize();
		IEntity shooter;
		if (weapon)
			shooter = weapon.GetRootParent();
		foreach (GZ_BatRoostEntity roost : s_aRoosts)
		{
			if (roost)
				roost.Shot(mat[3], dir, shooter, mass > 0.03);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! Has one of them gone off? All roosts may ask, it looks ten times a second at most
	static void Watch(float now)
	{
		if (!s_aShells || s_aShells.IsEmpty() || (now >= s_fWatched && now - s_fWatched < 0.1))
			return;
		s_fWatched = now;
		for (int i = s_aShells.Count() - 1; i >= 0; i--)
		{
			GZ_BatShell shell = s_aShells[i];
			bool gone = !shell.m_Entity;
			if (!gone)
				shell.m_vPos = shell.m_Entity.GetOrigin();
			if (gone || (shell.m_Trigger && shell.m_Trigger.WasTriggered()))
			{
				vector pos = shell.m_vPos;
				float radius = shell.m_fRadius;
				s_aShells.Remove(i);
				Blast(pos, radius);
			}
			else if (now > shell.m_fUntil)
			{
				s_aShells.Remove(i);
			}
		}
	}

	//------------------------------------------------------------------------------------------------
	//! \param loud  1 = a shot
	//! \param except  roost that made the noise itself
	static void Noise(vector pos, float loud, GZ_BatRoostEntity except)
	{
		if (!s_aRoosts)
			return;
		for (int i = s_aRoosts.Count() - 1; i >= 0; i--)
		{
			GZ_BatRoostEntity roost = s_aRoosts[i];
			if (!roost)
				s_aRoosts.Remove(i);
			else if (roost != except)
				roost.Hear(pos, loud);
		}
	}

	//------------------------------------------------------------------------------------------------
	//! The flashlight of a person
	//! \return false if there is none or it is off
	static bool Light(IEntity person, out vector from, out vector dir)
	{
		SCR_GadgetManagerComponent gadgets = SCR_GadgetManagerComponent.GetGadgetManager(person);
		if (!gadgets)
			return false;
		IEntity lamp = gadgets.GetGadgetByType(EGadgetType.FLASHLIGHT);
		if (!lamp)
			return false;
		LightEntity light = LightEntity.Cast(lamp.GetChildren());
		if (!light || !light.IsEnabled())
			return false;
		vector mat[4];
		light.GetWorldTransform(mat);
		from = mat[3];
		dir = mat[2];
		return true;
	}
}

//! Every shot shows a muzzle effect on the machines of the players near it
modded class SCR_MuzzleEffectComponent
{
	//------------------------------------------------------------------------------------------------
	override void OnFired(IEntity effectEntity, BaseMuzzleComponent muzzle, IEntity projectileEntity)
	{
		super.OnFired(effectEntity, muzzle, projectileEntity);
		GZ_BatSenses.Shot(projectileEntity, effectEntity);
		if (effectEntity)
			GZ_BatSenses.Noise(effectEntity.GetOrigin(), 1, null);
		GZ_BatSenses.Follow(projectileEntity);
	}
}

//! Thrown grenades
modded class SCR_CharacterControllerComponent
{
	protected bool m_bGZ_BatHook;

	//------------------------------------------------------------------------------------------------
	override void OnInit(IEntity owner)
	{
		super.OnInit(owner);
		if (!owner || System.IsConsoleApp() || !GetGame().InPlayMode())
			return;
		EventHandlerManagerComponent events = EventHandlerManagerComponent.Cast(owner.FindComponent(EventHandlerManagerComponent));
		if (!events)
			return;
		events.RegisterScriptHandler("OnGrenadeThrown", this, GZ_BatGrenadeThrown);
		m_bGZ_BatHook = true;
	}

	//------------------------------------------------------------------------------------------------
	override void OnDelete(IEntity owner)
	{
		if (owner && m_bGZ_BatHook)
		{
			EventHandlerManagerComponent events = EventHandlerManagerComponent.Cast(owner.FindComponent(EventHandlerManagerComponent));
			if (events)
				events.RemoveScriptHandler("OnGrenadeThrown", this, GZ_BatGrenadeThrown);
			m_bGZ_BatHook = false;
		}
		super.OnDelete(owner);
	}

	//------------------------------------------------------------------------------------------------
	protected void GZ_BatGrenadeThrown(int playerID, BaseWeaponComponent weapon, IEntity entity)
	{
		GZ_BatSenses.Follow(entity);
	}
}
