# Unit tests for individual modules.
#   make                     -> tests pe
#   make DUT=systolic_array  -> tests systolic_array
#   make DUT=feeder          -> tests feeder
#   make DUT=controller      -> tests controller
#   make DUT=readout         -> tests readout
SIM ?= icarus
TOPLEVEL_LANG = verilog
SRC = $(CURDIR)/../../src
VERILOG_SOURCES = $(wildcard $(SRC)/pe.v $(SRC)/systolic_array.v $(SRC)/feeder.v $(SRC)/controller.v $(SRC)/readout.v)

DUT ?= pe
TOPLEVEL = $(DUT)
COCOTB_TEST_MODULES = test_$(DUT)
SIM_BUILD = sim_build/$(DUT)

include $(shell cocotb-config --makefiles)/Makefile.sim
