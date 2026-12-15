--!strict
-- StarterPlayerScripts.DragonBreath (LocalScript)
-- Makes the Inferno Drake (Secret car) actually breathe fire from its mouth.
-- Works on every car model in Workspace that has a part named "FireMouth" (race cars, garage, turntable, previews).
--   * idle: a short fire snort every few seconds
--   * nitro: a big sustained fire blast while the car's model has attribute Boosting = true
--     (TypeRacerClient sets it when the nitro flame shows), or for 1.2 s when BreathBurst attribute changes.
local RunService = game:GetService("RunService")

local FIRE_TEX = "rbxasset://textures/particles/fire_main.dds"
local SMOKE_TEX = "rbxasset://textures/particles/smoke_main.dds"
local SPARK_TEX = "rbxasset://textures/particles/sparkles_main.dds"

local function seq(...)
	local pts = { ... }
	local out = {}
	for i = 1, #pts, 2 do
		table.insert(out, NumberSequenceKeypoint.new(pts[i], pts[i + 1]))
	end
	return NumberSequence.new(out)
end

local FLAME_COLOR = ColorSequence.new({
	ColorSequenceKeypoint.new(0, Color3.fromRGB(255, 245, 190)),
	ColorSequenceKeypoint.new(0.25, Color3.fromRGB(255, 170, 40)),
	ColorSequenceKeypoint.new(0.6, Color3.fromRGB(255, 70, 15)),
	ColorSequenceKeypoint.new(1, Color3.fromRGB(120, 15, 10)),
})

local function carModelOf(part: Instance): Model?
	-- nearest Model ancestor that is a whole car (has a PrimaryPart), else the nearest Model
	local first: Model? = nil
	local m: Instance? = part.Parent
	while m and m ~= workspace and m ~= game do
		if m:IsA("Model") then
			first = first or m
			if m.PrimaryPart then return m end
		end
		m = m.Parent
	end
	return first
end

local function emitter(parent: Instance, props: { [string]: any }): ParticleEmitter
	local e = Instance.new("ParticleEmitter")
	e.Rate = 0
	e.Enabled = false
	e.EmissionDirection = Enum.NormalId.Top
	e.LockedToPart = false
	for k, v in props do
		(e :: any)[k] = v
	end
	e.Parent = parent
	return e
end

type Breath = { mouth: BasePart, model: Model, flame: ParticleEmitter, core: ParticleEmitter,
	smoke: ParticleEmitter, sparks: ParticleEmitter, light: PointLight, nextSnort: number, burstUntil: number, k: number }
local breaths: { [BasePart]: Breath } = {}

local function setup(mouth: BasePart)
	if breaths[mouth] then return end
	local model = carModelOf(mouth)
	if not model then return end
	task.wait() -- let meshStyle finish placing/scaling the car
	if not mouth.Parent then return end
	-- forward = from the car's middle toward the mouth (the mouth sits at the nose)
	local center = model:GetBoundingBox().Position
	local fwd = mouth.Position - center
	fwd = Vector3.new(fwd.X, 0, fwd.Z)
	if fwd.Magnitude < 0.1 then fwd = model:GetPivot().LookVector end
	fwd = fwd.Unit
	local right = fwd:Cross(Vector3.yAxis).Unit
	local tip = mouth.Position + fwd * (mouth.Size.Magnitude * 0.15)
	local att = Instance.new("Attachment")
	att.Name = "BreathPoint"
	att.Parent = mouth
	att.WorldCFrame = CFrame.fromMatrix(tip, right, fwd) -- +Y (Top) points forward out of the mouth
	-- size everything to the car (template car is 12.8 studs long)
	local k = math.clamp(model:GetExtentsSize().Magnitude / 16, 0.4, 3)
	local b: Breath = {
		mouth = mouth, model = model, k = k, nextSnort = os.clock() + math.random() * 3 + 1, burstUntil = 0,
		flame = emitter(att, { Name = "DragonFire", Texture = FIRE_TEX, Color = FLAME_COLOR, LightEmission = 1, LightInfluence = 0,
			Size = seq(0, 0.9 * k, 0.3, 2.6 * k, 1, 4.2 * k), Transparency = seq(0, 0.15, 0.7, 0.45, 1, 1),
			Lifetime = NumberRange.new(0.45, 0.7), Speed = NumberRange.new(38 * k, 52 * k), SpreadAngle = Vector2.new(9, 9),
			Drag = 2.5, Acceleration = Vector3.new(0, 7 * k, 0), Rotation = NumberRange.new(0, 360), RotSpeed = NumberRange.new(-180, 180) }),
		core = emitter(att, { Name = "DragonFireCore", Texture = FIRE_TEX, Color = ColorSequence.new(Color3.fromRGB(255, 250, 215), Color3.fromRGB(255, 190, 60)),
			LightEmission = 1, LightInfluence = 0, Size = seq(0, 0.5 * k, 1, 1.6 * k), Transparency = seq(0, 0, 1, 1),
			Lifetime = NumberRange.new(0.2, 0.3), Speed = NumberRange.new(40 * k, 55 * k), SpreadAngle = Vector2.new(4, 4) }),
		smoke = emitter(att, { Name = "DragonSmoke", Texture = SMOKE_TEX, Color = ColorSequence.new(Color3.fromRGB(70, 60, 60), Color3.fromRGB(30, 28, 30)),
			Size = seq(0, 1.2 * k, 1, 5 * k), Transparency = seq(0, 0.6, 1, 1), Lifetime = NumberRange.new(0.9, 1.4),
			Speed = NumberRange.new(20 * k, 30 * k), SpreadAngle = Vector2.new(15, 15), Drag = 2, Acceleration = Vector3.new(0, 6 * k, 0) }),
		sparks = emitter(att, { Name = "DragonEmbers", Texture = SPARK_TEX, Color = ColorSequence.new(Color3.fromRGB(255, 200, 80), Color3.fromRGB(255, 80, 20)),
			LightEmission = 1, Size = seq(0, 0.35 * k, 1, 0), Lifetime = NumberRange.new(0.6, 1.1),
			Speed = NumberRange.new(30 * k, 48 * k), SpreadAngle = Vector2.new(22, 22), Acceleration = Vector3.new(0, -12, 0) }),
		light = Instance.new("PointLight"),
	}
	b.light.Color = Color3.fromRGB(255, 120, 30)
	b.light.Range = 16 * k
	b.light.Brightness = 0
	b.light.Shadows = false
	b.light.Parent = att
	breaths[mouth] = b
	model:GetAttributeChangedSignal("BreathBurst"):Connect(function()
		b.burstUntil = os.clock() + 1.2
	end)
	mouth.AncestryChanged:Connect(function()
		if not mouth:IsDescendantOf(workspace) then breaths[mouth] = nil end
	end)
end

local function snort(b: Breath, big: boolean)
	b.flame:Emit(big and 40 or 18)
	b.core:Emit(big and 20 or 8)
	b.smoke:Emit(big and 10 or 5)
	b.sparks:Emit(big and 14 or 6)
	b.light.Brightness = 4
end

RunService.Heartbeat:Connect(function(dt)
	local now = os.clock()
	for mouth, b in breaths do
		local blasting = b.model:GetAttribute("Boosting") == true or now < b.burstUntil
		b.flame.Rate = blasting and 140 or 0
		b.core.Rate = blasting and 70 or 0
		b.smoke.Rate = blasting and 18 or 0
		b.sparks.Rate = blasting and 30 or 0
		b.flame.Enabled, b.core.Enabled, b.smoke.Enabled, b.sparks.Enabled = blasting, blasting, blasting, blasting
		if blasting then
			b.light.Brightness = 3.5 + math.random() * 1.5
		else
			if now >= b.nextSnort then
				snort(b, false)
				b.nextSnort = now + 3.5 + math.random() * 3.5
			end
			b.light.Brightness = math.max(0, b.light.Brightness - dt * 8)
		end
	end
end)

local function consider(d: Instance)
	if d:IsA("BasePart") and d.Name == "FireMouth" then
		task.spawn(setup, d)
	end
end
for _, d in workspace:GetDescendants() do consider(d) end
workspace.DescendantAdded:Connect(consider)
